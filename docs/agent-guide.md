# apex: agent reference

For an agent that sets apex up, repairs it or changes it. Read it on demand (it is never loaded at session start): the
sections are meant to be jumped to. A person wants the [README](../README.md); a contributor also reads
[AGENTS.md](../AGENTS.md) and [CONTRIBUTING.md](../CONTRIBUTING.md).

apex runs a software project in stages. A phase is discussed, frozen, planned, checked, executed in waves of agents (each an
Orca worker in its own worktree), reviewed, and closed with a pull request that a review gate lets merge. Every step leaves a
file in the project's `.apex/` folder and a row in an audit log, so a session that dies is picked up from the files.

The doctor rows that check a project's apex setup (`framework ignore`, `framework fields`, `framework tags`, the harness registration) belong to
the tool that installs the plugin, and each row's cause and fix is in that tool's guide; this guide covers what a row points at.

## 1. Architecture: how the parts fit

```
bin/apex           the one entry point; routes a command through lib/apex/routes.py, loads only the module that command needs
lib/apex/          the engine: routes, config, state, plan; commands/ (one file per object), core/ (the gate's
                   logic: tags, record, globs, trusted, evidence, verify, arm, ci_gate, gh), execute/ (waves: prepare, spawn, run,
                   integrate, review, close, cost)
src/               the TypeScript, a package of its own; its tests start only through `node src/test/run.ts [name...]`
skills/<name>/     what the owner starts: SKILL.md and the references it loads
playbooks/         rules the skills and agents read by path: orchestrating, principles, stage-commands
agents/<role>.md   one agent each, the neutral source; agents/render.py writes agy's and Codex's forms from it
data/              stages.json (the stage table), tags.default.json (the tag catalogue), executor-brief.md
templates/         the files `phase new`, `heal new` and `milestone new` write
gate/ and .github/ the review gate: gate/review_gate.py, the reusable workflow review-gate.yml, checks.yml, tags.json
orca/              the Orca plugin: the status chip, the sidebar, and the reader of what they show (`src/reader/`)
orca-ui/           the source of the sidebar page; `npm run build` writes `orca/panel/`
plasma-plugin.json the manifest a setup tool reads: skills, harness, permissions file, settings, gate section, the guide
permissions.json   the allow rules a project's settings.local.json gets for apex's commands
tests/             plain scripts, one file each, run one by one or all with the loop in CONTRIBUTING.md
```

The pieces and who uses them:

- **Skills** (`catch-up`, `discuss`, `execute`, `gather-context`, `heal`, `premortem`, `recap`, `setup-documents`,
  `wayfinder`) are the
  owner's commands. A skill is a runbook for the orchestrating session; it calls `apex` commands and launches agents. In Claude
  Code the owner types `/apex:<skill>`; Codex and Antigravity have no plugin commands, so the owner asks for the skill by name.
  `setup-documents` is typed-only: it writes down
  what the person thinks of their project, so no agent and no skill may start it. `premortem` and `execute` start only on the owner's
  words (premortem is his sign-off, execute starts the code).
- **Playbooks** are read by path from the skills and agents, never injected into every agent: `orchestrating` (what a session does
  after the discuss, whichever command started it), `principles` (where a fix goes and the rules of the system, each with what
  enforces it) and `stage-commands` (the command that continues each stage).
- **Agents** are the twelve roles in `agents/`: `planner`, `pre-mortem`, `post-mortem`, `executor`, `reviewer`,
  `security-reviewer`, `review-verifier`, `researcher`, `demo`, `ui-walker`, `ui-verifier`, `skill-proposer` (the fixer and the
  resolver are modes of the executor, chosen by the brief). Each agent gets, by path in its brief, only what its job needs; a critic
  or a reviewer gets files, never the author's reasoning. See section 6.
- **`.apex/`** is the state, one writer per file (section 2). **Orca** supplies the workers and their worktrees: `apex wave run`
  needs the `orca` command line; discuss, plan and the mortems need it only outside Claude Code or for a critique by another provider's model.
- **The review gate** decides whether a pull request may merge from the tags of what it changes (section 5).

Where a harness lacks something, the text says so instead of failing: a file of the plugin is found with `apex path <file>`
(never a harness variable), and a session without the `Agent` tool starts a role with `apex agent start`.

## 2. Lifecycle and `.apex/` layout

A project's documents live in `.apex/[subprojects/<name>/]`:

```
project.md
adr/NNNN-slug.md        research/        durable/
milestones/vN/milestone.md
milestones/vN/phases/NN-slug/   context.md premortem.md plan.md postmortem.md audit.tsv research/ demo/
milestones/vN/phases/NN-slug/<NN.K-slug>/    a subphase (a part of the phase), the same files
milestones/vN/heal/NN-slug/     plan.md status.md research/   (documents only: no audit file, no stage)
```

Never write `audit.tsv` or another file a command owns by hand; a `.md` of `.apex/` is written by hand only
where a skill says so. A one-use document (a brief, a report) lives in its run's folder, never in a general one.

**The project's documents.** `project.md` and `identity.md`, `value.md` and `philosophy.md` in `durable/` say what the project is for, and
`discuss` starts from them. The skill `setup-documents` writes them from one conversation, only with lines the person confirmed, and
commits them with `apex docs commit`. `apex phase new`, `apex heal new` and `apex milestone new` make a blank `project.md` only when
there is no `.apex/` yet; `discuss` says in one line when one of the four is missing or `project.md` is still blank. `brand.md` and `design-contract.md` are not made by this skill.

**Stages.** `data/stages.json` is the stage table. A phase starts at `discuss` and moves
`discuss` → `premortem` → `planning` → `postmortem` → `executing` ⇄ `reviewing` → `phase-review` → `closed`; `cancelled` ends a
discuss.
Only the orchestrating session writes a stage, only with `apex stage <folder> <stage> --why-file -`; a refusal exits 1 with
`<a> -> <b> is not in data/stages.json` and writes nothing, and retrying changes nothing (the one other way to `closed`: `### apex stage`,
section 7). From the execution on the stage
is written on the part's folder (its subphase folder, or the phase folder when there are none).

**One writer per file.** `audit.tsv` gains a row only through `state.append_audit`, in a single write. A command that takes free text
has a `-file` twin of the option (`--why-file`, `--use-file`, `--reset-file`) that reads a file or, for `-`, stdin: pasted inside
double quotes, a backtick or `$(...)` runs in the shell, from a file it does not. Give the option or its twin, not both (exit 2).

**Exit codes** are the same across commands: `0` done, `1` a failure or a refusal of the data, `2` a usage error or an unusable
configuration, `3` the owner's move (a `needs-owner` stop; from `apex agent wait`, a worker asks; from `apex worktree`, the shared git setup changed), `42` an executor's worktree starts at the wrong commit, `43` the
project's `worktree_setup` failed, `77` NOT RUN (a tool, key or network is missing), `124` a wait that ran out. A check that cannot
run prints `NOT RUN, NOT ARMED`, and is neither a pass nor a fail.

## 3. Configuration and harness delivery

apex reads one file, `.claude/apex.json` of the project's main checkout, and only through `lib/apex/config.py`. From a worktree or any
subfolder it finds the main checkout's file through git's common directory. A setup tool (plasma) generates it: `plasma sync --apply
NAME` rewrites it from the project's file and from `plugin_settings.apex` of plasma's own `config/plasma.json`, so a hand edit there is lost on
the next sync. Where no setup tool writes the file, write it by hand to the schema:

```json
{ "schema": 1,
  "project": { "checks": ["npm test"], "default_branch": "main" },
  "models": { "executor": { "small": "haiku", "normal": "sonnet", "big": "sonnet" } },
  "rounds": 3 }
```

A hand-written file needs `project.checks` (the commands that gate a wave: `apex verify` and `apex wave new` refuse with none) and
`project.default_branch` (the session's phase branch starts from it and the closing's pull request goes to it; without it
the phase's worktree, the base check in CI, `apex verify` and the documents take the branch `origin/HEAD` names).

Keys left out keep the defaults in `DEFAULTS` of `config.py`, so a file may hold only what changes; a `models` entry may name one
role and one size. `schema` must be 1. A bad file is an error that names the fix; with no file the defaults apply and one line on
stderr says so. The roles and sizes are the `ROLES` and `SIZES` of `config.py`. `agents` names the agent a role's Orca worker runs
(`claude`, `antigravity` or `codex`; a role with no entry is `claude`), and each model is a name that agent takes: for Claude Code
an alias (`sonnet`, `opus`, `haiku`, `fable`), never a full model id; for agy a model id of `agy models`; for Codex an OpenAI id. A
role switched to another agent needs its `models` entry too. The planner defaults to `opus`: a plan with no Opus sets
`models.planner` to another alias.

### The keys

Every top-level key of `DEFAULTS`, with what it changes:

- `schema`: the file's format; must be `1`.
- `framework` (default `true`): whether the project runs on the framework; `apex discuss` stops when it is `false`.
- `project`: the project's own facts, listed below.
- `models`: the model alias for each role and size, seeded by `_seed()` (the planner on `opus`, the runner on `haiku`, the rest
  `sonnet` with the exceptions that function lists); `apex model <role> <size>` prints one and exits 2 on an unknown role or size.
- `agents`: the agent a role's worker runs (above); default `{"council": "antigravity"}`.
- `limits`: the most agents at once, a fixed number that nothing measures: `default_cap` is `{"supervised": 3}` (`default_cap.unattended`, which setup tools write, is taken and read by nobody) and
  `per_project` maps a role to its own number. Two roles are read: `executor`, by `apex wave run` and `wave new` as `cap` of the part's
  `args`, and `reviewer`, by `apex walk start` as `capacity`, the most walkers at once; a number for any other role
  does nothing. A value that is not a positive whole number is an error that names the key, never "no limit". The agents of other sessions
  are not counted; the older keys `on`, `ram_min_free_gb` and `ram_per_agent_mb` are ignored.
- `rounds` (default `3`): the cap of rounds a phase may use; `apex rounds <dir>` counts against it.
- `paths` (default `{}`): where a project's own tools are; `paths.verdict` is the verdict tool `apex discuss` reports to the demo agent.
- `shows` (no default): absolute paths of the main checkouts of other projects, whose phases and heals the Orca sidebar shows in this
  folder, after those of its own project; for a worktree the file of the main checkout counts. A path counts only when Orca lists it as
  a local git project, and the file of a shown project is not followed further. Only the sidebar reads it (section 6).

The `project` table:

- `project.name`, `project.main_checkout`: the project's name and main checkout; plasma writes them, and without a file they are the
  folder's name and path.
- `project.default_branch`: the branch pull requests go to, which `apex verify` treats as the default branch (plasma reads it from
  git; unset, the phase's worktree, the base check in CI, `apex verify` and the documents take the branch `origin/HEAD` names).
- `project.checks` (default `[]`): the commands that gate a wave; `project.checks_quick` (`[]`) are the quick ones `apex wave` runs in
  each worktree. At the end of a part the gate is GitHub CI when it can answer: with a GitHub origin, `gh` signed in and a workflow
  file named `ci.yml` in the repository's `.github/workflows`, apex pushes the phase branch (`apex/<milestone>-<phase>`, never forced)
  to `origin`, opens a draft pull request for it and takes the CI run on it for `project.checks`, so it needs push rights; with no
  GitHub origin or no such file, `project.checks` run here; with both, they never do: a pull request that conflicts with the default
  branch gets that branch merged in, and no `gh`, no run or a red base stops the run for the owner. A check CI cannot run goes in
  `checks_quick`, which always runs here. In a `checks_quick` command `{base}` is replaced, before it runs, by the commit origin
  already holds of the phase branch (`refs/remotes/origin/<branch>`), else the merge-base with the default branch, else the head
  before this merge: the range the next push sends, so a check can scan only the commits about to be pushed
  (`gitleaks git --log-opts="--text {base}..HEAD"`); every brief and a red check's `why` show the command with the sha filled in. A red CI
  run puts its failed jobs and the command that reads their log (`gh run view <id> -R <owner/repo> --log-failed`) in the brief of the
  fixer.
- `project.wave_ci` (`false`): CI after every wave, not only at the end of the part (a run of CI costs minutes, so it is opt-in). With
  it on, a project with CI, and a wave that is not the last, `apex wave run` pushes the phase branch (never forced) once the wave is
  merged and its quick checks passed, and starts the next wave's executors at once, from that head, while CI runs. The next wave's
  merge first waits for that verdict, by the head's sha. Green: it goes on. Red: a fixer scoped to the files of that wave's tasks, with
  the command that reads the log, starts beside the next wave's executors inside the cap of workers; its branch merges before the
  wave's own at that merge. The wave fixer is best effort: one that ends with no fix (it failed, asked, left no usable report, ran out of
  time or could not be started) spends no round and stops nothing, and when the run has an orchestrator, that chat gets one message
  with the fixer's own reason. A job still red after a wave fixer, one that fixed or not, gets no second one: it stays for the
  final gate, which decides. A CI that cannot be asked or shows no run is no stop either: the run
  says it has no verdict and the final gate decides.
- `project.check_timeout_s` (default `1200`): the seconds one check may run before apex stops it. `apex verify`, the gate, `apex wave new`'s
  base checks and `apex wave merge` use it, and a base check stopped by it is `NOT RUN` and names the limit it had. Anything but a
  positive whole number is an error that names the key.
- `project.protected_paths` (`[]`): globs a task may not write without the security review, added to the defaults
  (`DEFAULT_PROTECTED_PATHS` in `plan_form.py`).
- `project.production` (`{"branches": [], "commands": []}`): the branches a merge ships to users from and the commands that deploy; a
  deploy runs only through the consent window.
- `project.verdict_command` (default none): the command the demo agent runs to show a UI change in the app.
- `project.ui` (`false`): whether the project has a screen; `apex discuss` reports it.
- `project.app_run` (default none): how the UI walk starts and stops the app, an object of `up`, `run`, `down` and `url` (strings),
  and optionally `login`, `ready` (a text only the logged-in app shows) and `ready_timeout_s` (the seconds to wait for it, a positive
  number). An app that needs a login has `up` sign a demo session in and leave its cookies in the file `$APEX_WALK_STATE` names, as
  `{"cookies": [{"name": ..., "value": ...}]}`; apex reads it once the app answers. `login`, any text, says that `up` does so: apex never
  runs it, and with it set a start where `up` left no cookie fails.
- `project.worktree_setup` (`[]`): the shell commands `apex wave setup` runs in each new worktree, before any check.
- `project.team` (`false`) and `project.docs_branch` (`false`): section 4.
- `project.repos` (`{}`): the git repositories nested in the workspace's folder, each its own repository and no submodule: a table
  of a name to an entry with a `path` (relative to the workspace, a folder inside it) and, for that repository only, any of
  `checks`, `checks_quick`, `worktree_setup`, `protected_paths` and `default_branch`. An entry's key replaces the workspace's value
  and a key it leaves out is the default, never the workspace's: a plugin must not run the workspace's checks or setup. Every other
  `project` key stays the workspace's. A path outside the workspace or that is not a folder is a `ConfigError` naming the key. Run
  apex in such a repository, or in a worktree of it, and the workspace is its home: `.claude/apex.json`, `.apex/` and everything apex
  writes under `<workspace>/.git/apex` (`config.apex_dir`) stay at the workspace, while `config.repo_checkout` is the repository itself.
  A repository with a `.claude/apex.json` of its own is its own project and is never re-homed.

### Changing a key

The file is generated, so change its source and not the file. For plasma that is the project file's field (`config/projects/<name>.claude.json`
for a `project` key) or `plugin_settings.apex` of `config/plasma.json` for any other, then `plasma sync --apply NAME` (plain `plasma
sync` shows what would change). Not every key reads from there:
`project.name` is the project file's `project`; `project.default_branch` is read from git. Where no setup tool writes the file, edit
`.claude/apex.json` by hand. Either way, end a model change with `apex model <role> <size>` to show the new value is the one in force; no
command reads the other keys back, so re-read the file.

### What is not configurable

The fixed core is code and text, changed by a change to this plugin and never by a key: the stage table (`data/stages.json`), the plan's
format, the blocks that stay in every plan and report, the default protected paths, and the texts of the agents and skills.

### Delivery per harness

The manifest's `harness` lists `claude`, `codex` and `agy`. A setup tool delivers the skills to each (for Codex, `.agents/skills`),
and the agents render from their one neutral source: Claude Code loads `agents/<role>.md` as it is; `python3 "$(apex path
agents/render.py)" agy|codex --out DIR` writes the same roles in agy's form (its tool names, no `color:`) or as Codex's
`.codex/agents/*.toml`. Skills and playbooks find the plugin's files with `apex path <file>` and name a skill by its name; `/apex:<skill>`
is Claude Code's form of it.

### Platform

apex runs on Linux, Windows and macOS. On Windows `bin/apex.cmd` starts it from cmd.exe and PowerShell, a project's checks and
worktree setup run in Git's bash (`MSYS_NO_PATHCONV=1`), and what a run starts lives in a job object that ends with it. Without
`/proc` (Windows, macOS) cleanup reads a worktree lock's pid without its start time and lists no leftover processes. It needs Python
3.11 or newer; on Windows also Git for Windows, and `python` or `py` on `PATH` for the bare `apex` of the skills. The UI walk needs
agent-browser 0.43.0.

## 4. Team mode and the `apex-docs` branch

A project runs on five team rules when `team: true` is set, in the project file or in the shared file (it is `project.team`):

1. A phase is made with the issue's number (`apex phase new <slug> --issue <KEY>`: `42`, or `VIT-42` in another tracker), which a number already taken refuses.
2. A session binds only to its own phases: another person's phase is offered and attached to no one but its author, unless `--take`
   hands it over on purpose.
3. The `.apex/` documents are pushed straight to origin, by design and not by pull request: to the default branch, or to `apex-docs`
   when the project keeps them there. A default branch that takes pull requests only (`default_branch_protected`) refuses that push:
   keep them on `apex-docs`, or let them reach the default branch in the phase's pull request. Nor do they go to a default branch
   listed in `project.production.branches`: `apex docs commit` refuses before it commits, and the same two ways are left.
4. `apex phase list` fetches the place where the documents are kept and brings the others' phases; when it cannot, it says in one line
   what to run. `apex phase new`, `apex heal new` and `apex milestone new` fetch it too (when they cannot: step 3 of the next section).
5. The phase's author signs off its stop and gates; the review between people is the merge of its pull request by the people the team
   document names as mergers.

A project may keep a shared file in its checkout (plasma: `.claude/plasma-project.json`) that the whole team gets by `git pull`. It sets
the project's shape and its checks only: `plugins`, `checks`, `checks_quick`, `worktree_setup`,
`protected_paths`, `factory`, `factory_ui_bugs` and `linear_project` (accepted and ignored), `check_timeout_s`, `default_branch_protected`, `skills_keep`, `team` and
`docs_branch`. It never names MCP servers, and nothing in it adds a hook, a permission or an environment variable, with one exception: a
shared `plugins` that lists `apex`, on a machine where the plugin is installed, brings apex's permission rules. `framework: true`, the old
form, is refused.

### Keeping the documents on their own branch

A project, a team's or one person's, can keep the `.apex/` documents off its default branch, on one branch of their own, `apex-docs`: the
default branch then holds only code, a code commit on it is never touched by `apex docs commit`, and no pull request is added for the
documents. One setting chooses this, `docs_branch: true`, in the shared file (or in each person's project file), written by `plasma sync
--apply` to `project.docs_branch` (it needs no `team`, whose other rules stay a team's, and works beside `default_branch_protected`). With
neither, `apex docs commit` commits locally and pushes nothing. In order:

1. Set `docs_branch`, then run `plasma sync --apply`.
2. Each person runs `apex docs branch` once in their clone. The first one creates `apex-docs` on origin (one empty commit); every clone
   then makes `.apex/` a worktree of that branch, where it is, and hides it from the main checkout with the line `/.apex/` in the
   clone's own `.git/info/exclude`. No tracked file changes. It says first that every save is pushed to `apex-docs`: in a public
   repository everyone can read the documents.
3. From then on `apex docs commit` commits and pushes the documents to `apex-docs`, from a main checkout on any branch, and `apex phase
   list`, `apex phase new`, `apex heal new` and `apex milestone new` fetch it first. When they cannot (origin is out of reach, a commit
   is not pushed), they say in one line what to run and go on with what is on disk; with no `.apex/` on disk the last three stop there and
   make nothing, unless origin holds no documents yet. The last three also stop, with or without `.apex/`, when the setting, the clone and
   origin disagree about where the documents live (the clone is not set up, for one). The same holds for a team whose documents are on the
   default branch.

apex checks no text itself: a pre-push hook of the clone (plasma's personal-data check is one) runs at each of these pushes, from `.apex/`
for a save. A relative `core.hooksPath` is read from the main checkout. A push the hook refuses is not tried again, nothing reaches origin,
the line carries what the hook said, and the documents stay committed here: correct them and run `apex docs commit` again. A hook that reads
every commit refuses the earlier one still; the line names the command that takes the commits origin lacks back, a `git reset` to where it
left origin, which leaves the files as they are. Then save again, without a PATH when another session's documents were among them.

When origin refused a save before the setting was on, its commit is still on the local default branch. Take it back there, on `<default>`:
`git reset $(git merge-base HEAD origin/<default>)`, then `git pull --no-rebase`. Every local commit comes back as a change, and the
documents wait for step 2 and the next `apex docs commit`. When the pull names a document, move it out of `.apex/`, restore the file with
`git restore`, run the same pull again, and merge your change back by hand after the setup.

Documents already in `.apex/` that origin's `apex-docs` lacks stay, and `apex docs commit` publishes them. One whose path `apex-docs`
also holds with other contents is listed and refused: move it out of `.apex/`, run the command again, then merge by hand. The command
refuses, in one line and changing nothing, when the setting is off, there is no origin, origin keeps `.apex/` on its default branch or
on both branches, the checkout still tracks files under `.apex/` (run `git pull`), the local `apex-docs` branch has a commit origin
lacks, something is at `.apex-new`, or, on Windows, another process holds a file or folder inside `.apex/` open. Run again on a set-up
clone it says so and changes nothing; a run that stopped half way is finished by the next one.

### Moving the documents

apex never moves the documents between the default branch and `apex-docs`. A live team moves them by hand, once, with one person (the mover) and the others pausing; a person alone is the mover. In the commands, `<default>` is the name of the default branch. Until the move is done, apex refuses to set up or to publish where origin's documents are not.

A phase that is open goes on from its worktree after the move, its session still bound: every command uses the main checkout's `.apex/`. Its branch may still track an old copy; a stage, a round or evidence for a folder of that copy is refused, naming the live `.apex/`.

When the default branch takes pull requests only, or is a production branch, five things change:

1. Turning it on, everyone's first step: `apex docs commit` cannot publish there, so their documents, those of open phases included, are merged into the default branch by pull request. No other pull request that touches `.apex/` is merged between the mover's `git pull` and the merge of `move-documents`.
2. The mover commits on a branch of its own (`git switch -c move-documents`) and names it instead of `<default>` in the push. To start again there, use `git pull origin <default>`.
3. Once its pull request is merged, `git fetch origin` and `git switch -C <default> origin/<default>` come before the steps that are left.
4. Turning it on, after that merge, an open pull request or phase branch that still changes `.apex/` takes that out before it is merged. Do it in a linked worktree of that branch (its own, or `git worktree add <folder> <branch>`), never by switching the main checkout, where `.apex/` is the documents': merge the default branch into it (a conflict in `.apex/` may stay), then `git rm -r --cached .apex` and commit.
5. Turning it off, the mover pushes only its branch, `git push origin HEAD:refs/heads/move-documents`. After the merge and step 3, `git push origin :apex-docs` and then the commands that follow the push.

#### Turning it on

The documents are on the default branch and the team wants them on `apex-docs`.

##### Everyone, first

Publish what you have, and run this again until it says nothing to commit; then pause until the mover says the move is done (a document you did not publish can be replaced by the pull below).

```sh
apex docs commit -m "documents before the move"
```

##### The person who moves

Take `.apex/` out of the default branch's index:

```sh
git pull
git rm -r -q --cached .apex
```

Set `docs_branch` to true in the shared file and stage it with `git add`, if the team keeps the setting there. Then commit, and push both branches in one atomic push: `apex-docs` gets the documents' tree, the default branch the commit that removes them.

```sh
git commit -q -m "move the documents to apex-docs"
git push --atomic origin "$(git commit-tree HEAD~1:.apex -m 'apex documents')":refs/heads/apex-docs HEAD:refs/heads/<default>
```

If origin refuses the push, run `git reset -q HEAD~1` and start again from `git pull`. When it is accepted, set up your own clone:

```sh
plasma sync --apply
apex docs branch
```

##### Everyone else

When the mover says the move is done, bring the removal in (it deletes the copies of the documents you had published). If `git pull` stops on a document of yours, move that document out of `.apex/`, restore the file with `git restore`, run `git pull`, and merge your change back by hand after the setup.

```sh
git pull
```

Set `docs_branch` in your own project file if the team does not keep it in the shared file, then:

```sh
plasma sync --apply
apex docs branch
```

#### Turning it off

The documents are on `apex-docs` and the team wants them on the default branch again. Everyone first publishes as above (`apex docs commit` until it says nothing to commit) and pauses.

##### The person who moves

Make `.apex/` a plain folder again and remove the line that hides it:

```sh
git worktree unlock .apex
rm .apex/.git
git worktree prune
exclude="$(git rev-parse --path-format=absolute --git-path info/exclude)"
grep -vx '/.apex/' "$exclude" > "$exclude.new" || true
mv "$exclude.new" "$exclude"
```

Clear `docs_branch` in the shared file (or in your project file) and stage the shared file with `git add`. Then add the documents (read the `git status --short` it prints: only documents may be staged), commit, and push the default branch and the deletion of `apex-docs` in one atomic push:

```sh
git add .apex
git status --short
git commit -q -m "keep the documents on the default branch"
git push --atomic origin HEAD:refs/heads/<default> :refs/heads/apex-docs
git branch -q -D apex-docs
plasma sync --apply
```

##### Everyone else

Clear `docs_branch` in your own project file if the team does not keep it in the shared file. Then, while `/.apex/` is still excluded (so the pull keeps your folder), rebuild:

```sh
git worktree unlock .apex
rm .apex/.git
git worktree prune
git pull
exclude="$(git rev-parse --path-format=absolute --git-path info/exclude)"
grep -vx '/.apex/' "$exclude" > "$exclude.new" || true
mv "$exclude.new" "$exclude"
git branch -q -D apex-docs
plasma sync --apply
```

## 5. Review gate and tag catalogue

A pull request's merge rule follows from the tags of what it changes. `.github/tags.json` of the base branch (apex's
`data/tags.default.json` when the repository has none) gives each tag a `floor` severity and the path globs that carry it; a changed
path takes the highest floor of the tags that match it (`unmatched` when none does, `medium` by default), and a PR's severity is the
highest of its paths, its planner tags and any `sev:` or tag label (a label only raises). A repository's own catalogue replaces the
default one, except that the default's paths of `area:gate`, `area:hooks` and `area:secrets` stay `critical` in every repository: CI,
the recipe and the shared settings, agent hooks and settings, keys. The `protected_paths` of the repository's own committed recipe
`.claude/apex.json` count at the gate: a changed path one of them covers is `critical`. An entry of `project.repos` does not count
there: put its globs under a `critical` tag of that repository's `.github/tags.json`. An edit to what the checks run
(`trusted_edits`: the recipe or the shared settings, a workflow, any `package.json`, lock file or package manager's settings, a file a check names) or to the gate's own files is `critical`. Globs: `**` crosses `/`, `*` and `?` do not, a glob with an outer space, `{` or a backslash, or with an empty, `.` or `..` part, is refused (write `dir/**` for a folder, `?` for a brace in a name), every match
ignores case, and `vault/**` also covers `vault` itself (a submodule or a link), which never takes that path below `unmatched`. `apex tags check` prints the parcel, `<severity> [<tags>]: <why>`.

| Severity | Review | Passes when (at the head) | Merges |
|---|---|---|---|
| `low` | none | at once | armed by apex; GitHub merges |
| `medium` | one reviewer, another session and model than the author | a valid review record | armed by apex; GitHub merges |
| `high` | a council: two model families, blind to each other (or Opus and Sonnet when the record's `fallback` says why; never Haiku) | a valid review record | armed by apex; GitHub merges |
| `critical` | as `high`, one seat with the security lens | never: pending "owner merges" | the owner merges |

`owner_merges` in the catalogue is the severity from which a PR waits for the owner (`critical` when absent); a PR with a `review` label waits
too. The workflow `.github/workflows/review-gate.yml` runs on `pull_request_target` and `issue_comment`, both checking out the default
branch so a PR never judges itself, and `gate/review_gate.py` posts the status `Review gate` on the head commit. A status belongs to
the commit, not the PR, so every open PR into the default branch at that head counts together: their labels and files united, the
newest record deciding. A repository guarded by the setup tool calls this workflow from its own caller, pinned by commit; the
manifest's `gate` section (`workflow`, `script`, `catalogue`, `lib`) tells the setup tool where the pieces are.

**The record.** The evidence is a review record, a PR comment that starts with `<!-- apex:review-record -->`, posted with
`apex tags record --post --pr N FILE` after the same rules
pass locally (`--check FILE`). The newest collaborator record at the head decides. It is valid when every reviewer read every changed
file (one GitHub shows no patch for is included), no blocker is open and every fixed blocker was re-checked at that head; a new push
makes the gate pending until the reviewers re-check. A reviewer may instead say `read_at` (the head it read): that seat must have a
non-empty `looked_at` and counts beside one or more `recheck: true` reviewers, at least one at the head, each with a valid `read_at`
and non-empty `looked_at`, whose `looked_at` across rounds cover every file the seat's lacks (a fresh session, not Haiku, not the
author's model; it counts toward neither the two families nor the security lens). The record that
`wave close` writes gives each finding's id, severity and disposition and whether it is fixed, never its text, which stays in the run's
files. A record is self-attested: the gate catches a
missing review, a stale head, one family where two are owed and an unread file, not a false record. The author's model may be
`dependabot`, with the same review owed, only when GitHub's API shows that Dependabot opened every PR at that head and is the author of
every commit, each verified; `--check` cannot ask and says so.

**Arming.** Agents do not merge. `apex tags arm --pr N` arms GitHub's auto-merge as the owner, only when the PR is open, not a draft,
based on the default branch, the repository allows auto-merge and the default branch requires `Review gate`, its severity is below
`owner_merges` with no `review` label, and a `Review gate` already on its head names that severity; otherwise it says why not. A
PR GitHub could merge at once cannot be armed ("clean status", or "unstable status" when a check that is not required did not pass):
it is merged at that head when its `Review gate` is a success there. It never uses `--admin`. `wave close` runs label, record and arm in that order.

**Reading a pending gate.** `apex pr status N` prints the state, the checks that count (section 7), the gate's text and the head (`apex
pr wait` also keeps the PR's status comment, section 7). `pending` after a push means the record is for an older head; `owner merges`
means critical or an `owner_merges` severity; a gate that never posts means the workflow did not run (check the repository's Actions
policy and that the caller's pin exists).

## 6. Agents, briefs and execution

Every agent's brief is a file the launch gives by path. The roles:

| Role | Launched by | What its brief gives |
| --- | --- | --- |
| `planner` | `premortem` | the phase folder: `context.md` (its `## Decisions` and `## Assumptions`) and any critique, via `apex plan brief` |
| `pre-mortem` | `premortem` | `context.md`, `project.md`, the milestone, the open phases (`apex phase list --json`) and the open issues (`gh issue list --state open --limit 200`) |
| `post-mortem` | `premortem` | the plan, `context.md` |
| `executor` | `apex wave run` | one task of the plan: its files, tests and limits, with `context.md` and `plan.md` |
| fixer (an `executor` mode) | `apex wave run` | the findings to fix (one commit each) or the red check or gate, with the plan's files as scope and, when one was kept, the report of the newest earlier fixer of the same kind of failure (its `red`, `assumptions` and `outside`), as data |
| resolver (an `executor` mode) | `apex wave run` | the branch to merge in, the quick checks and the task trailers |
| `reviewer` | `apex wave close` | the diff `<base>..<head>`, `context.md`, `plan.md`, the success criteria with the measure of each and, for UI, the approved prototypes; never the author's reasoning |
| `security-reviewer` | `apex wave close` | the same diff and files and the protected paths the diff touches |
| `review-verifier` | `apex wave close` | the reviewer's findings and the diff |
| `researcher` | the orchestrator, in a discuss | one angle to read, `context.md`, and the file to write under the phase's `research/` |
| `demo` | the orchestrator, in a discuss | one UI decision, `context.md`, the folder to write and the verdict tool |
| `ui-walker` | `execute`, the UI walk | one axis (`breaker` or `critic`), a session, the run folder, the tramo's screens and a command budget |
| `ui-verifier` | `execute`, the UI walk | the mode (`tramos` or `verify`) and its inputs |
| `skill-proposer` | `execute` | `context.md`, `plan.md`, the phase branch and the base commit |

**What the roles hold to.** The planner puts an owner step (a login, a key, a purchase, an approval outside the repository) only on a
part boundary, with `review: blocking` on a task of the part before it, never between the waves of one part, which run without
stopping. The post-mortem has five lenses: intent and decisions, criteria, proportion, security, and what the plan names (it runs a
`grep` for who reads each list of files the plan changes, an `ls` of each file the plan names, and checks that every owner step sits on
a part boundary). A `ui-walker` never submits a form or triggers an action whose effect leaves the app (a real email, a payment, a call
to an outside service); a control that might is read, not used, and listed under "Not covered". A reviewer, a security reviewer and a
review-verifier prove a finding with a failing run of the project's own tests or the call path at `file:line`; they run only the
project's own tests, read-only commands and the commands their criteria name (a reviewer, a security reviewer) or a finding quotes (a
review-verifier); none writes and runs a script of its own.

**Launching.** In Claude Code the orchestrator uses the `Agent` tool with `subagent_type` `apex:<role>` and the model `apex model <role>
<size>` prints. A session that is not Claude Code starts the role as an Orca worker: write the brief to a file, `apex agent start <role>
--brief FILE` (it prints `{dispatch, run}`), `apex agent wait <dispatch>` (exit 3: the worker asks, answer it and
wait again), then release the worker with `orca orchestration worker-release`. `apex plan brief <dir> <step> --head` prints a `launch`
line that says which applies.

**A part's run.** `apex wave run --part-dir <dir> --branch <phase branch>` validates the part, checks its base, then
runs every wave and the gate, each agent an Orca worker; it prints `run <R> <done|failed|needs-owner>: <why>` and exits 0, 1 or 3
(before any worker: 1 a red base the part did not make; 77 a base check out of time; 2 a refusal). `--fix F`, `--from
gate` and `--resume R` take a correction, the gate again and a cut run up. `--orchestrator orca_session_id:<uuid>` sends
that chat each worker's question (or escalation), a stall notice and one status line at the end. Each title is in words (`<nr> asks: <question>`,
`<nr> is built`, `<nr> needs you`; `<nr>` is a part's number or a phase's name) and the numbers of the run and the worker are in the text. Orca's own `escalation` about a worker (a usage
limit, a prompt a person must answer) is told once and asks for no reply; the council seat at its usage limit is stopped and starts on
Claude, any other worker waits. The chat answers a worker by replying to the run's forwarded message (`orca orchestration reply --id <its id> --body-file -`; the run's progress line prints the
id): the run hands the reply to the worker as its coordinator, and the worker carries on in its worktree. A reply sent by a worker of the run is no answer. Each question and its
answer is kept per task in the run's `state.json`, and every later attempt of that task reads them in its prompt, the newest first
and cut at a cap, with all of them in `state.json`. With an orchestrator, an executor is told to ask instead of ending `failed` when
what stops it lies outside its code (its worktree, its scope, an owner step). A retry reads the reason of the failure first and
uncut up to a cap, then the rest of the earlier report, and the path of the kept report names what the cap cut.

An executor whose report is read but broken (not JSON, a `status` that is not its reply line's, a `done` with no branch git has or with
another than the run recorded for the worker, a `question` with no text) gets a repair note back as a follow-up to its own dispatch; one repair per task. A done report whose only
fault is an `outside` item is kept: each bad item is recorded as unreadable, with the item and the shape wanted, so it reaches the
owner. A `failed` report whose reason starts `no code change cures this:` goes to the owner without spending a round (the run stops
needs-owner) and stops every task beside it, so a worker uses it only when stopping the part is right;
the report of a wave-CI fixer, which is best effort, stops nothing. A fixer that ends with no commit, done or failed, ends the run
needs-owner with its own reason: the head did not move, so it is not gated again and no other fixer starts. A finding with no commit that its fixer's `reason` names by id stays open with that reason while the others merge (one it does not name goes to a repair fixer): the close's
re-check judges it, and a `--fix` run, which has none, ends needs-owner naming it after the gate. A task whose branch changed a file outside its own list whose floor
in `.github/tags.json` is above the task's own severity (Principle 12) has failed its attempt as a scope breach: a round is spent, and
the new attempt is told to drop the change and report the defect in `outside`.

A needs-owner stop is a pause (state `active`, workers kept, `--resume` carries on) when Orca gave a call no answer (a fault that passes is asked again first, for
`APEX_ORCA_RETRY_S`, 300 s, and a stop Orca cannot confirm is no answer, except that of a seat at its usage limit, which is asked again; a follow-up to a worker that gets no answer ends the run instead, and so does a worker that cannot be stopped after a change of the shared git setup), when Orca gave no clear answer to a worker's start (the resume asks it whether the worker is there) or to `worktree create` (the resume names the branch that may be left and makes another), when the shared git setup changed while a batch ran, when a read-only seat changed tracked files (or HEAD) in its worktree twice, and when the gate lost GitHub (no answer to `gh` or to the push); open
review findings, a fixer with no commit, rounds or the mechanical limit (two fixers per failure) used up and a red base the part did not make are ends, and
`--resume` refuses them. An interrupt is a pause too: to pause a run, interrupt its own terminal (`orca terminal send --terminal <handle>
--interrupt`). Its workers are stopped and kept, `--resume` sends each on from where it was, and `apex wave remove --run R` drops the run
instead. Ending the shell that started a run may leave the run alive: interrupt the run's terminal, or end the pid `apex wave list` shows (killed
outright, its workers go on), and then `--resume` or `apex wave remove --run R`. The review runs once at the close (`wave close`).

**Worktrees.** With Orca on the `PATH` every worktree apex makes is an Orca worktree under `~/orca/workspaces/<project>/`: the phase's
(`apex worktree phase`), each executor's, the UI walk's app (`<part>-ui-walk-r<K>`) and a second model's critique seat (`apex worktree
seat`, removed with `apex worktree remove`). They are children of the phase's worktree when one holds the phase branch. Without Orca
they are plain git worktrees under `<main checkout>/.claude/worktrees/`. A reviewer reads an Orca worktree and never a clone. An agent
that writes starts with `apex base <sha>` and `apex scratch new <run> <unit>` and keeps its report and `TMPDIR` in that folder.

**Orca plugin.** `orca/` is an Orca plugin (Orca 1.4.291 or later): a status bar chip and the "apex" sidebar panel for the workspace in
view, both fed by the reader in `orca/src/reader/` (section 7, under `apex panel`). In a folder whose `.claude/apex.json` names other
projects under `shows` (section 3), both show those projects too, also when the folder has no documents of its own.
The sidebar shows the whole phase at once: who is
asked for (the orchestrator's line), the agents done and the price, the subphases, a map of the waves with the agents of the open one,
the goals, checks, findings and pull requests before the merge (with the severity that the review gate gave the pull request and, opened, whose move it is and what the tags that decided mean), and what happened. Its name opens the list of the milestones, their
phases and the history of the heals. It has no buttons that change anything: a click opens an agent's tab or workspace, its report once
it is done, the orchestrator's chat or a pull request on GitHub. The worker reads every 5 s and after an event of Orca, keeps each
agent's last tool calls from the `agent.tool.after` hook (`live.ts`), and starts apex as this checkout's `bin/apex` through Python
(`apex.cmd` on a Windows PATH cannot be started without a shell). The page is a React app whose source is `orca-ui/`, bundled into
`orca/panel/` (committed: Orca does not bundle and a panel has no network): `npm ci && npm run build` there after a change to it or to
`orca/src/`, `npm run check` fails when the committed bundle is stale, `npm test` and `npm run types` check the page and the reader,
and `npm run preview` draws it outside Orca. Load the plugin with `orca plugin dev load <plugin folder>/orca` (Orca prints a
fingerprint and the access it asks for; approve with `--approve <fingerprint>`), remove it with `orca plugin dev unload`. Its tests are
`orca plugin test` (no process runs: the worker's runner is replaced).

## 7. Commands

One section per object of `lib/apex/routes.py`, the one table that names a command (an object alone runs its default verb). `apex
--help` lists every command grouped by object; a command is a file `lib/apex/commands/<name>.py` with a `main(argv)`, and its help
is the fifth field of its row there. A command asked for loads only its own module. An old name is refused with
exit 2 and one line `apex <old>: now 'apex <new>'`; `apex decision`, `apex state decision`,
`apex project state`, `apex wave revert` and `apex linear` are gone and refused with the line that says where their job went (`apex linear`: issues are in the
project's own tracker, read and written with its own tool, `gh issue` where that is GitHub).

**The door to TypeScript.** A command whose name is in `routes.TYPESCRIPT` is in `src/main.ts` and not in `lib/apex/commands/`: its row
stays as the others, and `bin/apex` finds `node` on `PATH` and starts `src/door.mjs` with the same arguments, input, output and exit
code. Without a Node of the version `src/package.json` asks for (24.12 or newer), that command says so in one line and exits 1; every
other command works as before. `apex daemon` and `apex factory` are the first that are there.

### apex model

`apex model <role> <size>` prints the model for a role and size from `.claude/apex.json` of the main checkout, or the seed. Exit 2 on an
unknown role or size, naming the valid ones, or on an unusable configuration.

### apex path

`apex path <file>` prints the absolute path of a file of the plugin, relative to its folder, the same on every harness. Exit 1 when the
plugin has no such file, 2 for an absolute path or one that leaves the folder.

### apex rounds

`apex rounds <dir>` counts a phase's implement-verify rounds against the cap (`rounds`). `--use "<why>"` (or `--use-file F`) spends one,
`--reset "<why>"` (or `--reset-file F`) restarts the count. A red `apex verify` alone spends none.

### apex stage

`apex stage <dir> <stage> [--why TEXT | --why-file PATH]` changes the stage of a phase only where `data/stages.json` allows
it, writing one row of `audit.tsv`. A refusal is exit 1 and a row never written. For work finished outside the steps, and only at the
word of the owner, `closed --why "<where the result lives>"` (or `--why-file`) is taken on a phase folder (never a part nested in it) from any stage that is not an end.

**Which chat leads a phase.** After a change that was taken, in a chat of Orca, `apex stage` writes
`<Apex's folder>/leads/<key>.json`. Apex's folder is `<git common dir>/apex` of the repository that holds the phase's documents,
also when the command is typed in another one.

```json
{ "schema": 1, "phase": "milestones/v1/phases/02-name", "orca": "<ORCA_AGENT_SESSION_ID>",
  "claude": "<CLAUDE_CODE_SESSION_ID>", "at": 1800000000 }
```

`phase` is the folder of the phase from `.apex/` on, with `/` (a subproject's begins `subprojects/<name>/`); for a part it is the
phase that owns it. `<key>` is `phase` with every `/` as `--`. `claude` is null without that variable, and `at` is whole seconds,
UTC. There is one file for a phase: the newest chat replaces the one before. Without `ORCA_AGENT_SESSION_ID` nothing is written
and an older note stays. A note that cannot be written is one line on stderr and never fails the stage. The only writer is
`apex stage`; the reader is the Orca sidebar's (`orca/src/reader/`).

### apex verify

`apex verify [--json] [--pr N]` runs the project's checks on a clean tree at the exact commit and records the evidence row.
Exit 0 green, 1 red, 2 cannot prove the commit. Each check runs within `project.check_timeout_s`. With `--pr N`, on a project with CI
(section 3), it reads CI's verdict at HEAD instead of running the checks: it reads CI, pushes and waits for nothing and runs no local
check, and writes the evidence row and the PR's evidence comment (`<!-- apex:evidence -->`). Exit 2 and nothing posted when CI has no
finished run at HEAD (none, or one still going: push and wait, then run it again), when HEAD is not the head of the PR on GitHub (it
names both shas), and when HEAD moved while it ran. With no CI the checks run here, and plain `apex verify` runs them always.

### apex discuss

`apex discuss [--json] [--phase PHASE]` is what the discuss opens with, read-only: the configuration, the phases and the
models, as one JSON with or without `--json`. `--phase` takes the same forms as `apex phase find`.

### apex panel

`apex panel [--cost] [--prs]` prints, as one JSON, the phase of the workspace it runs in and its newest run, read-only and binding no
session. The phase is the workspace's: a phase branch `apex/<milestone>-<NN>-...` names phase NN, a worker's branch `apex-wt/<run>-<unit>` the
phase of that run, anywhere else the phase `apex session` resolves, or none with the open ones in `candidates`. It gives the phase (stage,
part, branch, progress), the roadmap of its milestone, the phase's newest run with each worker's role, agent, model, state, start and
worktree, and the activity log, newest first: the audit rows and the runs' and workers' starts and ends. It reads only files. `--cost`
adds each worker's API-list-price $ from its worktree's transcripts (null, never 0, when none was read) and the phase's `apex wave cost`
total; `--prs` adds this repository's open pull requests (none from a fork) on the phase's branch or a part's, each read as `apex pr status` reads it, with what the owner may
do (`can_arm`, `can_merge`, `merge_needs_admin`). With no GitHub origin or no `gh`, `prs` is null and `prs_error` says why. Exit 0, 2 for a
usage error or outside a repository.

#### The reader in TypeScript

`orca/src/reader/` reads everything there is, where `apex panel` gives the newest run: the documents of each project, the runs in every
repository they were built in, the transcripts of Claude Code, and what `orca`, `apex wave list`, `gh` and `git` answer. It writes
nothing and no reading waits for a program; one that fails or is late is named in the picture's `silent`. No text of a chat, a question
or a transcript is in the picture. The picture's shape has a number, `schema` (`shape.ts`, now 1), which goes up when a field goes away
or changes its meaning. Which chat leads a phase comes from the note of `apex stage` or the newest run. The sidebar reads through it. To
look at it or to time it:

```
node orca/src/reader/main.ts --home <main checkout>... [--also <repository>]... [--at <folder>] [--item <id>]... [--time]
```

It prints the picture as JSON after the programs have answered; `--time` prints the time of that first reading and of a second one that
does not wait, the picture's size and the age of each answer. Exit 2 without `--home`.

### apex daemon

The factory's daemon leads threads with nobody watching. A thread is one build and one review of a plan, on a branch `factory/<id>` in a
workspace of its own, up to the review record on its draft pull request. `apex daemon start` starts it in the background; it first looks
for `git`, `gh` with its login, `gitleaks`, Python and Orca, and says what is missing (exit 1). `run` runs it in front, for a server's
own service (exit 1 when one runs already). `stop` ends the daemon only. `status` says whether it runs and lists each thread with its
status (`queued`, `running`, `waiting` for an answer, `stopped`, `done`, `needs-owner`, `failed`), what waits for the owner first, and the
last thing told about it: a question, a quiet agent, an agent that waits at a usage limit.

A thread starts from `origin/<project.default_branch>` of the project's configuration, else from `origin/HEAD`, never from what is checked
out; with neither it is `needs-owner`.

Every two seconds it takes the requests and starts a driver for each thread that may move: one program for each thread, started apart, so
that it lives on when the daemon ends. A driver ends when its thread waits for somebody or has ended. One that fails writes why on its
thread, and another is started a minute later, then after twice as long for each failure that follows, at most an hour.
A stop or an answer does not wait for that.
Everything is in `~/.apex-daemon/`, or in the folder `APEX_DAEMON_HOME` names:
`requests/`, and for each project `threads/<id>/` (`thread.json`, `events.jsonl`; kept) and `plans/<id>/` (removed when the thread is
done or failed).

### apex factory

`apex factory build <folder>` makes a thread from a plan made by hand: a folder with a `plan.md`, which is copied, so the folder may go
afterwards. It starts the daemon when it is off and prints the thread's id. Exit 0, 1 when the daemon cannot start, 2 for a usage error,
a folder without `plan.md` or a folder outside a repository.

### apex card

`apex card KIND FOLDER [--words-file PATH|-] [--limit] [--pr N]` writes one card of the chat as a page and prints the one line that
shows it, `::orca-visual{file="..." title="..."}`, which the lead puts in its reply. It is typed in the worktree where the part is built,
as `apex wave run` is: runs and pull requests are looked for from there. The kinds: `waves` (some waves done), `built`, `look` (a part
ready to look at), `ask` (an open question), `fail`, `stop`, `plan`, `merge` (the owner's to merge), `merged`, `finished` (a phase) and
`heal`. `merge` and `merged` take `--pr N`; `--limit` says on `stop` that a usage limit cut the run.

Where the numbers come from:

- Waves and tasks: the plan. Agents and their states: the `state.json` of the part's runs, those of a close left out. A task that was
  tried again is one agent, and its repairs (`fix*`, `resolve*`) are agents of their own.
- Time: the time in which at least one agent worked, so two side by side count once. A paused agent counts from its last start. A time
  since a question, a failure or a stop counts from that moment.
- Price: the API list price of the Claude agents' transcripts, over all their tries, within the time of their run. A finished phase
  counts the lead's own work too, so it is more than the sum of its parts.
- Checks and pull requests: GitHub.

A value nobody knows is left out, and no text of a question goes on a card. The sentence of an agent is `did` of its report, when it has
one. A finished wave with several tasks takes its name and sentence from the lead: the command says on stderr which waves need them and
what their tasks did, and `--words-file` takes `{"1": {"name": "...", "did": "..."}}`.

A card is shown once, and again when there is something new: the page stands in the folder of the chat (`ORCA_CHAT_SCRATCH_DIR`)
under a name that ends in a hash of what the card is about. Exit 0 with the line on stdout; exit 0 with nothing there and one line on
stderr when it was shown before, there is nothing to say yet, there is no chat of Orca or its folder cannot be written; exit 1 when the
card would not be true or its facts cannot be read; exit 2 for a usage error, words that are not in their form or a folder that is not there.

### apex agent

`apex agent start <role> --brief FILE [--size S] [--agent A --model M] [--worktree P] [--title T]` starts the role's agent as an Orca
worker, with the agent and model `.claude/apex.json` names for it, the body of `agents/<role>.md` and the brief as its spec, and prints
`{dispatch, run}`. Exit 0, 2 for a usage error, an unknown role or an unusable configuration, 1 when Orca refused. `apex
agent wait <dispatch> [--timeout S]` returns once the worker settled and prints `{state, line}`: exit 0 for
`succeeded`, 1 for `failed` or `stopped`, for a worker whose session exited without settling, or for an Orca that stopped answering, 124 past the timeout. It then closes
the tab `start` made as the sender, known by its title. While the worker has an open question, `wait` returns with exit 3 and prints
`{state, question, answer}`: run the command in `answer` with your answer on stdin, then `wait` again. The poll pauses
`APEX_AGENT_POLL_S` seconds (default 5). `apex agent answer <dispatch> --body-file FILE|-` replies to the worker's oldest open
question: exit 0 when given, 1 when none is open, the answer is empty or Orca refused, 2 for a usage error.

### apex session

`apex session [--json] [--session ID]` says which phase the session is in, binding it when exactly one is open. `apex session attach`
binds the session to a phase folder, a subproject or the root.

### apex phase

`apex phase list` shows the milestones and phases of a scope with each phase's stage, and its heals, open or closed. `apex phase new <slug>` makes the next phase folder
and binds the session to it. `apex phase find [vM --phase N[.K]] [--json]` prints the folder of a phase or part by its number, one form,
as in `v1 --phase 8.1` (a milestone may be a version, `v1.102`; `.1` only for a part): with nothing it is the bound phase, else the
only open one, else exit 1 listing the open phases; a bare number or part of a slug is refused with the form to type. `apex phase
remove <dir>` deletes a phase whose discuss was cancelled and nothing else (it refuses one holding `premortem.md` or `plan.md`).

### apex heal

`apex heal new <slug> [--milestone vN] [--subproject S]` makes the next heal folder of the current milestone: `plan.md` and `status.md`,
documents only, no stage. In a project with no `.apex/` or no milestone it makes them first, `project.md` and v1, as `apex phase new` does;
a `--milestone` that does not exist is refused. A heal fixes problems (fixes, deletions, refactors, tests, docs and the small features
that fix the problem); anything that would grow the system leaves as a phase or a milestone. `Closed: <date>` (YYYY-MM-DD) directly under the title of
`status.md` closes it; `apex phase list` shows which are open (`heals` in its `--json`). Under it comes one line of what was done, and
directly under that `Pull requests: 554, 555, example/other#71`: every merged pull request of the heal (a number alone is of the
project's own repository), left out when there is none. A merged pull request of a repository that is not public is not named in that
line, because the documents may be public: the line of what was done says how many there were. The Orca sidebar's reader takes a heal's pull requests from this line and from
the names of branches.

### apex subphase

`apex subphase new <phase dir> <slug>` makes the next subphase folder of a phase, one part of it.

### apex milestone

`apex milestone new [vN | vN.M]` makes the next whole milestone of a scope, or the one named, and `.apex/` with its `project.md` when
there is none. Neither a phase nor a heal needs it first: each makes v1 by itself.

### apex audit

`apex audit <dir> [--kind K] [--last N]` prints the rows of a folder's audit log as TSV under its header.

### apex docs

`apex docs commit -m MESSAGE [PATH...]` commits the `.md` and `.tsv` files, the `demo/` pages and the `board/` files (`.excalidraw`, `.svg`, `.png`,
`.jpg`: a phase's design boards; not a `board/` inside `demo/` or `research/`) of `.apex/` in the main checkout, and nothing else, except that with `project.docs_branch` a file that branch tracks already is committed whatever its name, changed or deleted. A file that `git rm --cached` took out and the ignore rules match is left as it is: the branch keeps its last saved text until you commit that removal with plain git. Several sessions share that checkout: name your phase's or heal's folder, and only the documents under the PATHs are
committed, deleted ones included. A commit that git refuses (a hook) leaves the index as it was. In a team project, or with
`project.docs_branch`, it then pushes them (section 4, which also says what to do when a pre-push hook refuses); in any other they stay local.

`apex docs branch` sets a clone up to keep `.apex/` on origin's `apex-docs` branch, once per clone (section 4), after saying that every
save is pushed there, where everyone can read it if the repository is public.

### apex plan

`apex plan lint <dir> [--json]` checks the structure of a phase's `plan.md` (and each subphase's), `premortem.md` and `postmortem.md`:
a task lists at most 12 files (warning), 15 (error unless `## Size` says why), 25 (error); exit 1 on an error. `apex plan brief <dir>
<premortem|plan|postmortem> [--head]` prints the brief the step's agent runs; `--head` prints the
`launch` line. `apex plan status <dir> <step>` is the status line of a step once it ran; `<dir>` alone says where the whole chain stands.

A task of `plan.md` may carry a `title`, a non-empty text that only the sidebar reads. An Apex from before this key refuses a plan that
has one (`unknown field`), so give a plan titles only when everybody who checks it has a version that knows the key.

### apex tags

`apex tags list [--base REF] [--json]` prints the catalogue in force and where it came from. `apex tags check [--base REF] [--phase DIR]
[--labels a,b] [--json]` prints the parcel of `base...HEAD`. `apex tags audit [--base REF]` warns where 10 or more non-test importers or a
committed hook command put a file above its floor (exit 77 with no Python file). `apex tags sync [--apply]` lists the catalogue's tags
and severities missing as GitHub labels and, with `--apply`, adds them (never edits or deletes). `apex tags label --pr N
[--base REF] [--phase DIR]` puts the parcel on the PR as labels, a severity only raised, and disarms an armed PR it raises to
`owner_merges` or above. `apex tags arm --pr N` arms auto-merge (section 5; exit 1 with the reason, 77 without `gh` or its login).
`apex tags record (--check FILE | --post --pr N FILE) [--head SHA]` judges a review record, or posts it. `--post` posts nothing (exit 1)
when GitHub lists a file for the PR that git does not, since the gate judges GitHub's list; its one line says why and what to run: push the
head, fetch the base, or refresh the PR's base, which GitHub keeps stale on a stacked PR after its parent is merged. Never add an unread
file to the record. A record that holds a path of the machine is refused with the place it is at, since the comment is public: in a text, a
drive with a name of two or more characters after it (`X:/name`) or a home folder (`/home/<x>`, `/Users/<x>`, `/<letter>/Users/<x>`; a web
route of that form too: reword it); in `looked_at`, any absolute path. When the comment is `unchanged` after a refresh, run the gate's last
job again. With no `--base` these verbs read the catalogue at `origin/<default_branch>`, at the local branch when origin has none here,
and with no apex configuration at `origin/HEAD`.
A `phase:v2-14` or `phase:to-place` tag is carried in the parcel and
never changes its severity.

`apex tags judge --ask FILE` answers another program (plasma's guard, the factory) with the gate's own code. FILE is JSON:

```json
{"paths": ["a/b.py"], "patterns": ["a/**"], "catalogue": {"schema": 1, "unmatched": "medium", "tags": {}}}
```

`paths` and `patterns` are required lists (each may be empty), `catalogue` is optional (without it, the default branch's, as
`list` reads it, so only then must it run in a repository); any other key is refused. It prints one JSON object:

| Key | What it holds |
|---|---|
| `catalogue` | the catalogue used, checked |
| `paths` | for each path, `{"severity", "tags"}` of that path alone, the default catalogue's kept paths and `area:protected` of the built-in protected globs included |
| `patterns` | for each pattern, the paths of the question it covers, ignoring case |
| `owner_merges` | the severity from which the owner merges |
| `severities` | the severities, lowest first |

A path's answer does not include what depends on the project's recipe `.claude/apex.json`: its `protected_paths`, and the edits to
what its checks run (`trusted_edits`: a `package.json`, a lock file, a file a check names), which `check` and the gate add. Exit 0
answered; 2 a question it cannot read or a wrong catalogue, with one line that says why (the other verbs end with 1 for a wrong
catalogue).

### apex walk

The UI walk. `apex walk start --dir D --part N --round K [--repo P]` starts the app and a headless browser and arms the run; `apex walk
stop --run R | --dir D` closes the run's browser sessions, removes its login and profiles and stops the app; `apex walk browser --run R
SESSION VERB [ARGS...]` is the walkers' one way to the browser (only the agent-browser verbs a walk may use); `apex walk converge --run
R` turns the verifiers' `verified-*.json` into `fix.json` (for `apex wave run --fix`) and `contradicted.json`.

### apex pr

`apex pr status N` prints one line and writes nothing to GitHub: the PR's state, checks passed of those that count, `Review gate` and
its text, auto-merge on or off, and the head. A check counts when the base branch requires it: apex reads the required names from GitHub
(the base branch's rulesets and its classic protection, and `isRequired` on each check), a required name that has not reported yet is
pending and never green, and a red check that is not required does not stop a PR reading green. Where no check is required, or the
required names cannot be read, every check counts, and a read with nothing but `Review gate` to count is never green: unless something
else decides (a failure, the owner's move), `wait` ends at the timeout (exit 124). Of a workflow's runs at the commit for one event, a
check of an older run counts only when the newest run has a check of that name too; a name that only an older run reported still has
to report when it is required or nothing is; a name the workflow no longer has stays pending until the next push. The newest run is the one whose first check run started last (the higher run id when
equal), so an older run started again as a whole is the newest. A name is read once per workflow (or app) and event, from the one of
its check runs that started last, so a rerun replaces only its own older run. The read is retried on a transient failure and goes page by page; a
page that cannot be read, or a push while it was read, decides nothing. `apex pr wait N [--timeout S]` polls every 30 s and, at the
first read that decides (or at the timeout), writes the PR's status comment and prints that line with its outcome: exit 0 merged, 1 a
failed required check or gate, a conflict or closed unmerged, 3 the owner's move (the gate says owner merges, a `review` label, or all
green and not armed), 124 still waiting at the timeout (default 1500 s, so it ends before Claude Code's 30-minute background limit; run
it again), 2 a usage error or no such PR, 77 without `gh` or its login.

The status comment is the first collaborator's comment of the PR that starts with `<!-- apex:pr-status -->`, created or edited in place and not
written again when unchanged. It says what to do (the owner merges, auto-merge is armed, a required check is failing, or waiting),
the severity and tags `Review gate` gives, what is still owed, the state and head, and a table of every check with whether it is
required and its state. It refreshes each time a `wait` settles, and not on `status` or on a poll between; a read cut by a push
writes none. A comment that cannot be written is a line on stderr and never changes the exit code. For an account that is no
collaborator of the repository, apex finds no comment of its own, so each `wait` adds a new one at its end, the timeout included,
and so does each `apex verify --pr`.

### apex wave

`apex wave --run R [--part-dir D]` says whether a run's gate passed (`--part-dir D --facts` says what a finished part left). `wave new
--part-dir D --branch W` only validates and checks the base, printing the part's args; with `--from close` (no `--fix`) it prints the
args the close builds for its own review, for a driver that runs that review itself. `wave run` runs a
whole part (section 6). `wave close --phase D [--pr N] [--reuse] [--no-arm] [--orchestrator ID]` is the one review of a phase and its
record, then labels, post and arm: `--reuse` starts no agent, using a finished review of that head or exiting 1, and `--no-arm` leaves
out the automatic merge. For a plan folder in no repository the close prints no cost block. With `--orchestrator` it moves into an `apex close <phase>` terminal and sends that chat one status,
`<nr> is reviewed`, `the review of <nr> failed` or `the review of <nr> needs you`. `wave cost --phase D [--json]` prints what a phase cost per role for both budgets (the
orchestrator's chat and subagents, the workers, the Gemini seats counted and never priced, the council fallbacks) in at most 8
`cost:` lines, which `wave close` also ends with, saved in the phase's `research/cost.json`; exit 2 with no run of the phase, 77 when no
Claude token could be read. An agent's price counts only the time of its run, since a worktree's folder can be used again. `wave list` shows one line per run (`--json`: also the planned waves, the workers and the last events; `--phase D`: only the runs of the phase folder `D` and of its parts).
`wave list --open` is what Plasma's update asks before it changes anything (`busy` in `plasma-plugin.json`): one line per run it must wait
for, or per state file nobody can read, and nothing when there is none; exit 2 is no answer. A cut or paused run counts as open until it is resumed to its end or removed.
It does not see a run in its first checks, which has no state file yet, nor the last seconds of `wave close`, which labels, posts and arms after its review run has ended.
The steps `wave run` makes are commands too, each recorded in the run's files: `wave merge --part-dir D --run R (--branches B... |
--final)` joins the branches and runs the gate; `wave report` judges an executor's report (a task whose branch changed a file outside its own list whose floor in `.github/tags.json` is above the task's own severity has failed its attempt (a scope breach, a round spent; section 6): Principle 12; the catalogue is read at the run's base and at HEAD, the higher floor, trusted edits counted as the gate counts them, and one that cannot be read stops the run as unproven); `wave review` writes a review pass's briefs
and `wave findings` reads it; `wave fix` decides whether a failure may be fixed, spending a round (a finding's fix is a commit of its own with its
`Apex-Finding` trailer: `git revert <sha>` undoes it); `wave remove --run R` removes what a run's waves left (the worktrees its `state.json` or its `wave merge` calls recorded, each only at that path and on that branch: a worktree of a run driven by hand that no `wave merge` named is yours to remove); `wave setup [--force]` runs the project's
`worktree_setup` in the current linked worktree (exit 1: it failed). `wave merge --update` brings `origin/<default branch>` into the
phase branch before the work: a branch with no commit of its own is fast-forwarded to it (the run's base is then a commit CI
already checked), one with commits is merged, and a close always merges.

### apex worktree

`apex worktree phase --phase D` makes the worktree of each repository of a phase, through Orca or git, and prints `{path,
branch, id}` per line. A phase branch the clone has only as `origin/<branch>` starts from that; nothing is fetched. `apex worktree seat --phase D --step premortem|postmortem` makes the worktree of a second model's critique, under
the phase worktree when one holds the phase branch. `apex worktree remove --path P` removes a seat once the shared git setup is
unchanged and it is clean; exit 3 on a change, 1 on a stray file.

### apex base

`apex base <sha> [--worktree P]` is step 0 of an agent that writes: exit 0 when the worktree starts at the commit, 42 when not, 43 when
the project's `worktree_setup` failed in it.

### apex scratch

`apex scratch new <run> <unit>` makes and prints the folder git ignores, in the agent's own worktree, where it writes its report
(`report.json`) and keeps its `TMPDIR` (`tmp/`). The main checkout is refused: exit 2, `not a linked worktree`.

## 8. Setup and recovery recipes

**Enable apex in a project.** With plasma: list `apex` in the project's `plugins` and run `plasma sync --apply NAME`; it writes
`.claude/apex.json`, the permission rules and the ignore block. By hand: write `.claude/apex.json` (section 3); `Bash(apex:*)` and
the rules of `permissions.json` in `.claude/settings.local.json` are optional and spare questions. Check with `apex discuss --json`
(the configuration and the models it resolves) and `apex model executor normal`.

**Set the checks.** `project.checks` are what gates a wave and must pass at the exact commit; put what CI cannot run in
`project.checks_quick`. Prove them with `apex verify` on a clean tree. Add the paths a task may not write without a security review to
`project.protected_paths`.

**A stage is stuck.** Read the last rows with `apex audit <dir> --kind stage --last 5` and `apex session --json`. `apex stage` refuses a
change `data/stages.json` does not list: take the allowed path (for instance `phase-review` → `executing`) instead of retrying. A
discuss cancelled before `premortem.md` exists is removed with `apex phase remove <dir>`.

**Rounds are used up.** `apex rounds <dir>` shows the count against `rounds`; an owner decision spends or resets one with `--use-file` or
`--reset-file`. Past the cap the phase stops needs-owner: do not reset it to get around the stop.

**A run was cut.** `apex wave list` shows each run and its last step; `apex wave run --resume R` polls the workers again by dispatch (a
dispatch Orca no longer knows ends the resumed run needs-owner, naming it). `apex wave remove --run R` clears what a finished run left; on a cut run whose
workers Orca gave no answer about, the run stays `active`, nothing is removed and the same command asks again (with no `orca` program on the machine, it ends).

**An orphaned worktree.** `apex worktree remove --path P` removes a critique seat; for an executor's, the run's `wave remove` does. A
worktree with a stray file is left (exit 1): read it first.

**A `Review gate` that stays pending.** `apex pr status N` first. A gate that says `pending` at an older head wants a new review record
(`apex tags record --check FILE`, then `--post --pr N FILE`); one that says `owner merges` waits for the owner by design; one that
never posted means the workflow did not run, so check the repository's Actions policy for `pull_request_target` on the workflow and
that the caller's pin exists in the provider's repository. Never use the admin bypass.

**`apex` says NOT RUN or exits 77.** A tool is missing: `gh` and its login, `orca` on the `PATH`, or network. Install or
sign in; the code did not fail.
