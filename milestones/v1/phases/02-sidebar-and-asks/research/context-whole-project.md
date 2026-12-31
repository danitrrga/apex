# The whole project, and what the factory phase changes under the sidebar

Read on 2026-12-31. Apex at `37f874bf`. Plain paths are relative to the Apex repository. `P:` is the Plasma repository (Apex sits in it at `plugins/apex`). `F:` is `P:.apex/milestones/v2/phases/07-factory`, which other agents were editing during this read, so its line numbers can move.

## Components

| Part | What it does |
|---|---|
| `lib/apex/commands/panel.py` | Builds the one JSON of `apex panel [--cost] [--prs]`: "Nothing is written and no session is bound" (`:5`). |
| `orca/src/worker.ts` | Plugin worker: runs `apex panel`, merges it with Orca's agent facts, posts a View and the status chip, runs the focus and PR actions. |
| `orca/src/model.ts` | Types of the JSON (`:10-86`) and the pure functions that fold it into the View. It has no imports, and `orca-ui` imports it. |
| `orca/src/run.ts`, `protocol.ts` | Starts `bin/apex` through Python, and `gh` (`run.ts:35`, `:81`). Panel requests `sidebar.get`, `.refresh`, `.focus`, `.action` and the event `sidebar.changed`. |
| `orca/orca-plugin.json` | One panel, one status bar item, events `workspace.changed` and `agent.status.changed`, hook `agent.tool.after`, capabilities `workspace:read`, `workspace:write`, `agent:read`. |
| `orca-ui/src/` | React: `App.tsx` (header, four tabs), `WaveView`, `PlanView`, `PrsView`, `ActivityView`, `parts.tsx`, `bridge.ts`. `orca-ui/build.mjs` bundles it into the committed `orca/panel/`. |

Modules `panel.py` reads (`panel.py:26-28`, `:187`, `:207`):

- `config`: `main_checkout`.
- `state`: `plan_root`, `scope_root`, `phases`, `milestones`, `current_milestone`, `subphases`, `resolve`, `summary`, `last_stage`, `part_in`, `subproject_of`, `phase_paths`, `read_rows`, `sessions_dir`.
- `core.stages.progress` (`lib/apex/core/stages.py:87-109`), `core.gh.origin`.
- `execute.run`: `all_states`, `running`, `runs_folder`.
- `execute.cost`: `projects_dir`, `_folder_tokens` (private), `price`, `phase_cost`.
- `commands.pr`: `read`, `decide`, `action`, `_held`, `_passed`, `GATE_TEXT`.
- `sysutil.program`, and the programs `git` and `gh`.

## Flow

1. Every 5 s, and on each workspace or agent event, the worker finds the workspace in view (`worker.ts:47`) and runs `apex panel` in it (`worker.ts:10`, `:103-119`).
2. `panel.main` reads every run state of the main checkout, then picks the phase: from the branch name (`apex/...-NN`, or a worker's `apex-wt/<run>-...`, `panel.py:56-74`), else `state.resolve` (`:77-84`). With several open phases and no bound session, `phase` is null and only names come back in `candidates`.
3. It builds the roadmap, the phase info, the phase's newest run and the activity (`panel.py:251-261`).
4. Every 30 s the worker also runs `apex panel --cost --prs` (`worker.ts:11`, `:85-101`).
5. Orca's side: agent state from `agent.status.changed` and the last tool call from `agent.tool.after`, both kept in memory per workspace (`worker.ts:148-160`), joined to a worker by its worktree path (`model.ts:176-180`).
6. `model.view` folds it (`model.ts:170-206`). The worker updates the status bar and posts `sidebar.changed` (`worker.ts:77-83`).
7. Actions: a click on a worker focuses the known terminal of its workspace, else opens the workspace (`worker.ts:171-183`). PR buttons run `apex tags arm`, `gh run rerun`, `gh pr merge` (`worker.ts:203-226`).

### The JSON of `apex panel`, field by field

Printed with sorted keys (`panel.py:271`). "Unused" means I found no use in `orca-ui/src`, `model.ts` or `worker.ts`.

| Field | Built at | UI that uses it |
|---|---|---|
| `project` | `panel.py:255,257` (`state.summary`) | `App.tsx` header crumb and "No apex project here"; chip (`model.ts:222-243`) |
| `candidates[]` | `panel.py:84` | `App.tsx:86-90`, a plain list that cannot be clicked; chip count |
| `phase.name`, `.dir` | `:92` | header title and tooltip; chip; `worker.ts:115` drops the old cost read when `dir` changes |
| `phase.milestone` | `:92` | header crumb; `PlanView` section title; chip tooltip |
| `phase.stage` | `:91-92` | header, `PlanView` rail and `planStep`, chip, `needsYou` |
| `phase.part`, `.parts` | `:92` | header (`App.tsx:33`), `PlanView` rail |
| `phase.branch` | `:93` | `PlanView` stats; `PrsView` empty text; chip; the PR filter (`panel.py:214`) |
| `phase.progress` | `:94` | header bar (`App.tsx:22,31`) |
| `roadmap[]`: `name, stage, open, current, parts[{name,stage}]` | `:97-106`, one milestone only | `PlanView`: parts of the current row (`:13`), milestone list (`:46-62`) |
| `run.run`, `.part` | `:126` | `WaveView` run line (`:88-94`) |
| `run.state`, `.result.status` | `:126-127` | run line label and dot; `needsYou` (`model.ts:213-217`). `result.why` reaches the UI only inside activity text |
| `run.alive`, `.step`, `.started` | `:126-127` | pulse, label, elapsed; `alive` also decides worker state (`model.ts:162`) |
| `run.waves[{n,tasks[]}]` | `:124-125`, task ids only | `WaveView` `Strip` (`:64`) |
| `run.workers[].unit, role, agent, model` | `:114` | worker rows; `agent` and `model` through `modelName` |
| `run.workers[].state, released, asking, line` | `:114-115` | `workerState` (`model.ts:158-167`); `line` is the settled tooltip and failure text |
| `run.workers[].started, worktree` | `:114` | elapsed and order; `worktree` joins Orca's facts and finds the terminal |
| `activity[{at,kind,text}]` | `:130-161`, newest 40 (`:31`); kinds are audit `stage`, `evidence`, `round`, plus `run`, `worker` | `ActivityView` |
| `cost.workers{unit:{usd,tokens}}` (`--cost`) | `:164-173` | `usd` on worker rows; `tokens` unused |
| `cost.phase{usd,unread[]}` (`--cost`) | `:174-180` | header figure and `PlanView`; `unread` unused |
| `prs[]` (`--prs`) | `:183-211`, open PRs only (`:230`) | `PrsView`: `number, title, url, head, severity, gate{state,text}, checks{passed,total,failed,pending}, armed, action, why, owner, can_arm, can_merge, merge_needs_admin, error`. Unused: `head_ref, state, tags, merge_state` |
| `prs_error` | `:267` | `PrsView` empty text |

## Limits

### What the approved look needs that `apex panel` does not give

The list is `design/sidebar/NEXT.md:28-30`.

| Item | Is the source written? | File and writer | How the prototype read it |
|---|---|---|---|
| Task titles | **No field.** The plan format has no `title` key (`lib/apex/plan.py:238-239`). Real plans carry `### T1: <title>` headings in the body (`P:.apex/milestones/v2/phases/24-one-command-update/24.1-update-command/plan.md:122-198`). I found no rule or lint that asks for them. | `plan.md`, written by the planner | typed by hand (`design/sidebar/round9/data.mjs:5`) |
| What a task waits for | **Yes**: `tasks[].depends_on` and `.wave` (`plan.py:248-263`). `run.args.waves[].tasks[]` drops `depends_on`; it keeps `id, type, size, ui, files, brief, trailer` (`lib/apex/execute/prepare.py:514-516`) | `plan.md`; `runs/<R>/state.json` | by hand (`data.mjs:5`) |
| When an agent ended | **Not recorded.** A worker record has `started` and no end (`lib/apex/execute/run.py:793-795`). Derivable from the mtime of the report copied at release (`run.py:997-1006`), of the `<n>-report.json` step, or the transcript's last time | run folder; Claude transcripts | transcript (`snap.py:25-37`) |
| Times of an agent's steps, last steps in words | **Not by Apex.** Claude transcripts hold each tool call with a time and often a `description`. Orca gives the worker only the latest call, in memory (`worker.ts:155-160`) | Claude Code's transcript folders | `steps.py`, `snap.py`, Claude transcripts only |
| Price by kind of work | **Computed, not in the panel.** `cost.phase_cost` (`lib/apex/execute/cost.py:428`) gives per-role, orchestrator and subagent-type figures; `apex wave cost --phase D --json` prints them; `apex wave close` saves `<phase>/research/cost.json` (`lib/apex/commands/wave.py:311-320`). The panel keeps only `total` (`panel.py:175-177`) | transcripts; `cost.json` only after a close | `price_at.py:24-31` maps roles to orc, plan, build, review, fix |
| Price over time | **Missing.** No module buckets by time. Each transcript message has a timestamp, and `cost._usage` yields it (`cost.py:62-73`) | transcripts | `spend.py:8-33` (22 buckets, through the private `_usage`) |
| Goals | **Yes**: `criteria[{id,text,measure}]` in the plan and in `state.args.criteria` (`prepare.py:529`) | `plan.md`, `state.json` | hand-typed texts (`data.mjs:124`) |
| Goals met | **Only after a review**: `{id,met,evidence}` in the `<n>-findings.json` steps and the part's summary (`lib/apex/execute/integrate.py:683-686`; `facts.py:105-119`) | `runs/<R>/` | invented (`data.mjs:124` onward) |
| Findings by state | **Yes, and computed**: `cost.findings_cost` (`cost.py:215`) counts found, fix, fixed, consider, dismissed. `research/close-record.json` has each finding with its disposition (`close.py:13,33`) | `runs/<R>/<n>-findings.json`, `-integrate.json` | invented counts |
| Several active phases | **The parts exist, nothing joins them.** Live runs: `run.all_states` plus `run.running`. Chats bound to a phase: `<apex folder>/sessions/<id>.json` = `{subproject, phase_dir}` (`state.py:442-452`). `state.open_phases` includes never-started ones and only one milestone (`state.py:372-376`) | as named | invented (`data.mjs:56`) |
| Phases of other milestones | **A command exists**: `apex phase list --json` gives all milestones, their phases (name, dir, stage, open, author, subphases) and heals (name, dir, open) (`lib/apex/commands/state.py:128-146`). It first runs `_pull_default()`, which may fetch and fast-forward shared documents (`state.py:129`, `:390-397`), so it is not read-only like `panel` | each phase's `audit.tsv` | `phases.json`; v1 and v3 names invented (`data.mjs:111-112`) |

Round 9 also draws things beyond that list:

- **Every agent of the whole phase.** The panel sends only the newest run (`panel.py:259-260`). Earlier waves and review rounds are in earlier runs.
- **Planner and research agents** are in-chat subagents. They are in no run state, only in the orchestrator's transcripts (`cost.py:368-377`).
- **The orchestrator's state and what it does.** Apex writes neither. `state.json.flags` names the chat (`orca_session_id:<uuid>`) when a run has one (`run.py:54`, `:357`). Orca's state is kept per workspace, not per chat (`worker.ts:148-152`).
- **The text of a question.** `panel` sends `asking` as a boolean. The text is in `state.json["relay"][id].text`, written only when the run has an orchestrator (`run.py:554`, `:612`).
- **Merged PRs, commit count, time per stage.** `prs` lists open ones only (`panel.py:230`). Stage times can be derived from the `date` of `stage` rows in `audit.tsv`.
- **Price of past phases.** `research/cost.json` is rare: 2 files against 13 phase `audit.tsv` files in Plasma. The prototype hard-coded figures (`data.mjs:109`).

`design/` is excluded from git in this checkout (`.git/info/exclude:14`), so a worktree does not have round 9 or the scripts. The scripts and `snaps.json` hold absolute home paths, so they must stay off any public branch. `snap.py` and `spend.py` use private functions (`panel._run`, `_activity`, `_cost`, `cost._usage`).

### The factory phase of Plasma (v2/07)

Status (`F:context.md:3`): "open again (2026-12-31): the owner brings the whole move of Apex to TypeScript into this phase. Agents map it (`research/ts-*.md`); the plan files are from before this and are written again."

**The whole move** (`F:context.md:41`): "All of Apex moves to TypeScript inside this phase, in subphases, normal Apex on the daemon included; no phase or milestone of its own for it. Agents map everything first, and nothing is executed before the whole is aligned. This replaces "in the next phase" and "stay in Python for now" in the lines above." Also: "Plasma's own move comes after this phase closes".

**The daemon and `apex wave run`** (`F:context.md:28`): "A daemon in TypeScript stays on and controls every step... A command such as `apex wave run` only asks the daemon, so no run opens a terminal tab in a workspace." The same line's "Normal Apex moves to it in the next phase" is replaced by line 41. Line 29: "Normal Apex keeps the Python loop until it moves, and then that loop is deleted."

**Panel and sidebar.** I found no mention of `apex panel`, `panel.py`, `orca/src`, `orca-ui` or the sidebar in `context.md`, `plan.md` or the four part plans. The nearest lines are:

- "none: no screen in the first version" (`F:context.md:79`).
- "Each thread keeps a list of what happened, in order and outside the project's folders, in the form Marshal Factory uses, so that a page can be built on it later" (`:50`).
- All the factory's files are in its own per-repository folder under the Apex home, outside every project (`F:plan.md:120`, paraphrased).

The mapping files do mention it:

- `F:research/ts-3-commands-and-state.md:116`: "K. `panel` | 272 / 250 | the run loop, `pr`, cost | the Orca sidebar goes blank | low; move last or replace".
- Same file, `:75`: "`panel` and `wave list` ask whether a run is alive through that lock, so they move with the run loop." `:141` lists the `panel` JSON among what must stay the same.
- `F:research/ts-1-build-loop.md`, finding 5: "`list`, the sidebar, `cost`, `--facts`, `close` and `remove` all read `runs/<R>/state.json` and `runs/<R>/<n>-<step>.json`. 07.1's `thread.json` and `events.jsonl` serve none of them."
- Same file, "biggest risk in a half move": "A Python command reads a run as alive only with a live pid *and* a held branch lock (`cleanup.py:239-245`). A Node daemon cannot take that lock, so a run it writes in the same format reads as dead".
- `F:research/ts-5-install-and-connections.md:90`: "`A:orca/src/model.ts` has no imports and already is the shared type of `apex panel`'s output (`orca/`, `orca-ui/`), so the daemon can share it."
- `ts-3:151`, in a question for the owner: "a stopped daemon stops phases, documents and the sidebar."

**Order of the parts.** The written plan (`F:plan.md:96-99`) is: 07.1 daemon and build loop, 07.2 issue to pull request, 07.3 Plasma side, 07.4 nobody watching. None of their listed files is `panel.py`, `orca/` or `orca-ui/` (`plan.md:18,33,47,61`). Files the sidebar leans on that they edit: `lib/apex/execute/run.py` (part 4, `open_runs`), `lib/apex/config.py` (parts 2 and 4), `lib/apex/routes.py` (parts 1 and 4). That plan predates line 41: its `not_built` still says the full rewrite "comes after this phase closes" (`plan.md:73`).

**When the sidebar's files get rewritten: no written plan says yet.** The mapping files only suggest orders. `ts-3` puts `state` at piece D and `panel` last at K ("Order is a suggestion"). `ts-5:94` moves Apex code to `.ts` behind the same command line first, with `bin/apex` still Python. This phase's `context.md:25` leaves the order of the two phases to be agreed with v2/07.

A full move rewrites these things the sidebar depends on: `bin/apex` and its launcher (`orca/src/run.ts:35-47`), `commands/panel.py`, `state.py`, `config.py`, `core/stages.py`, `execute/run.py` (run files and lock), `execute/cost.py`, `commands/pr.py`.

**History.** The newest commits of the folder are `bc6cc404` "the plan in four parts, and its check", `255acb95`, `ec4c3591`, `7308d49b`, `00e8f137` (2026-12-30 and 31). Seven files of the folder had uncommitted changes. The last `audit.tsv` row (2026-12-31T00:41Z) moves the stage back to `discuss`.

### Open Apex issues that touch this

| No. | Title (shortened where long) | In one line |
|---|---|---|
| 135 | The sidebar shows no phase from the main checkout | It must show the bound chat's phase with several phases open (cause in `panel.py:77-84`). |
| 105 | Three wishes: run messages, the history of heals, decision pages | Folded into this phase. |
| 134 | What the clean-up of the engine left undone | Holds the closed-phase fault; `asking` is read before whether the run lives (`model.ts:160` before `:162`); `panel.py` loads the whole run module every 5 s; `test_panel.py` measures fixed times; a refusal reads as "No apex project here". |
| 137 | Normal Apex runs through the factory's daemon | Its text says "the next phase"; `F:context.md:41` now puts it inside v2/07. |
| 32 | fwx in Orca: what comes after the first sidebar | A bar in the chat, a keep-warm sign, runs without a terminal. |
| 31 | One task, one thread in Orca | Workers scatter a task over many rows (label `decision`). |
| 117 | A heal has no way into the wave runs | The heal skill names no run, so heals normally show none. |
| 118 | A lead that is itself a worker cannot send a second message | A messaging limit of `apex agent`. |
| 132 | A resumed run counts the hours it was cut off against the time limit | Run time accounting. |
| 120 | Small points left over from runs and reviews | Includes: a worker's question is heard only once `apex agent wait` runs. |
| 138 | Study: the factory's agents in T3 Code | Bears on the host adapter; lists the sidebar among what could be lost. |

### The closed-phase fault

- **The line:** `orca-ui/src/App.tsx:33`. `<Dot tone="working" />` is unconditional, and `· part N/M` shows whenever `p.part !== null`. Neither looks at the stage.
- **Why `part` survives closing:** `state.summary` sets `part` and `parts` from the last row that names a part (`lib/apex/state.py:573-575`), and for an ended phase overrides only the stage (`state.py:582-584`). `panel.py:92` passes it on.
- **Seen:** `panel._phase_info` on the closed Plasma phase v2/24 returned stage `closed`, part 2, parts 2, progress 1.0. So its header reads "closed · part 2/2" with a working dot.
- `stageState`, `rowState` and `partState` in `model.ts` do handle `closed`; the header uses none of them.

### Other limits

- The plugin's TypeScript and the committed bundle are not checked in CI. `orca-ui/build.mjs:4` says "no CI job does yet", and the only Node job I found in `.github/workflows/checks.yml` is the website's. Tests exist: `orca/src/*.test.ts` and `tests/test_panel.py`.
- `orca/orca-plugin.json` is `critical` in `.github/tags.json:10`, so a change to it waits for the owner.
- The panel has no network, so its built files are committed (`docs/agent-guide.md:525`).

## Files read

- Apex: `AGENTS.md`; `lib/apex/commands/panel.py`; parts of `commands/{state,wave,walk}.py`; parts of `lib/apex/state.py`, `plan.py`, `plan_form.py`; `core/stages.py`; `execute/cost.py`; parts of `execute/{run,prepare,integrate,close,facts,brief,review,report,orca}.py`; `data/stages.json`; `templates/phase/plan.md`; `orca/src/{worker,model,run,protocol}.ts`; `orca/orca-plugin.json`; `orca-ui/src/*.tsx`, `bridge.ts`; `orca-ui/build.mjs`, `package.json`; `design/sidebar/NEXT.md`, `price_at.py`, `spend.py`, `steps.py`, `snap.py`, `round9/data.mjs`; this phase's `context.md`.
- The saved run folders of Plasma phase v2/24, mostly for their keys.
- `F:context.md`, `plan.md`, `premortem.md`, `postmortem.md`, `audit.tsv`; searched passages of the four part plans and of `research/`, including `ts-1`, `ts-2`, `ts-3`, `ts-5`.
- GitHub issues of Apex, with `gh issue list` and `gh issue view`.

## Unproven

- The `ts-*.md` files were still being written: `ts-3` changed between two reads, and no `ts-4` existed. I read only searched passages, and nothing of `ts-6` beyond one search hit.
- The four part plans were searched, not read whole.
- I did not run `apex panel`, the sidebar or any test. I ran only the one `_phase_info` call above.
- Whether Orca can focus the exact chat tab of the orchestrator was not checked (`NEXT.md:24` leaves it open).
- Whether a non-Claude agent leaves any step log that Apex could read was not looked at.
- Issues 134, 120, 72, 119 and 33 were searched for matching lines, not read whole. Issue 29 was not opened.
- Could not write the report file: the worktree guard refused the path.
