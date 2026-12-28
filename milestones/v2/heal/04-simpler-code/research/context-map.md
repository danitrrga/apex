# Context map: the whole code of apex

Read at commit `0da5b10` of the default branch. Paths are relative to the repository; `X/` stands for `lib/apex/`.

How each number was made:

- **Measured**: the command ran once in the clean copy with an audit hook on `subprocess.Popen`, on Windows, Python 3.12, with no session id, no open phase and 5 run states on disk.
- **From the code**: counted by reading the call sites, not run.
- **Times**: taken while a timed test run was going on in the same copy, so they are noisy; the minimum says more than the median.

## Where time goes, in short

| What | Figure | Source |
|---|---|---|
| One `git` start | min 17-21 ms, median 23-26 ms | measured |
| One `python -c pass` | min 82-87 ms, median 101-168 ms | measured |
| `python bin/apex --help` (loads `routes.py` only) | min 125-176 ms | measured |
| `bin\apex.cmd --help` (probes `python -c ""` first, `bin/apex.cmd:13`) | min 464 ms | measured |
| Git Bash `bash -c true` | min 381-919 ms | measured |
| Git Bash `bash -c "python bin/apex --help"` | min 732-1266 ms | measured |
| Git Bash `bash -c "bin/apex --help"` | min 1608-2743 ms | measured |

`bin/apex` line 2 starts `sh -c`, then a probe (`python3 -P -c "import sys"`), then Python again for the command itself (`bin/apex:2`). On the measured machine `python3` is a shell script in front of Python, so its share of the last row is larger than where `python3` is the interpreter.

The same questions are asked of git again and again inside one command:

| Command (measured) | Process starts | Distinct command lines |
|---|---|---|
| `apex panel` | 25 | 7 |
| `apex session --json` | 20 | 6 |
| `apex wave list`, and with `--json` | 17 | 3 |
| `apex discuss --json` | 16 | 4 |
| `apex session` | 16 | not counted |
| `apex phase list`, without its pull | 10 | 4 |
| `apex phase find v2 --phase 1` | 10 | not counted |
| `apex tags check --base REF` | 7 | 7 |
| `apex tags list --json` | 7 | 7 |
| `apex wave list --open` | 2 | 2 |
| `apex model ROLE SIZE` | 2 | 2 |
| `apex path FILE`, `apex --help` | 0 | 0 |

The cause is one function. `config._home` (`X/config.py:188-208`) calls `_repo`, which starts two processes each time: `git rev-parse --git-common-dir` (`X/config.py:99`) and `git config --file ... core.worktree` (`X/config.py:105`). Nothing keeps the answer. These public functions each go through it:

- `main_checkout` (:211), `apex_dir` (:219), `setup_commands` (:304), `docs_branch` (:360), `team` (:381), `load` (:396); `docs_shared` (:375) goes through it twice when `team` is false. `repo_checkout` (:113) calls `_repo` itself.

| Function (measured) | Starts |
|---|---|
| `config.load`, `config.apex_dir`, `state.team_gate("find")` | 2 each |
| `state.plan_root`, `state.check_moved` | 4 each in a linked worktree (3 in the main checkout, from the code: `X/state.py:87-98`) |
| `state.resolve` | 10 |
| `verify.default_names` | 2 (4 with the `config.load` beside it) |
| `integrate._default_refs` | 4 (6 with `config.load`) |
| `integrate._changed` | 9 (11 with `config.load`) |
| `guard.snapshot` | 6, of them 4 distinct |

`bin/apex:92-100` calls `state.check_moved` before every command of `routes.PLANS` (`X/routes.py:98-103`): `state`, `discuss`, `plan`, `rounds`, `stage`, `docs_branch`, and `wave` but for `list`, `remove`, `setup`, `base` and `scratch new`.

## Imports each common command pays for

`X/routes.py` is data and imports nothing; `bin/apex:101` imports only the module asked for. What that module then imports is this (measured; "import" is the best of 3 runs of `-X importtime`, on the busy machine).

| Command | Modules loaded | Of them apex's | Import | Standard library worth noting |
|---|---|---|---|---|
| `apex session --json`, `apex phase list` | 89-90 | 14: `commands.state`, `config`, `core.globs`, `core.stages`, `core.tags`, `docs_branch`, `plan`, `plan_form`, `routes`, `state`, `sysutil`, `util` and two packages | 139 ms | `argparse`, `ctypes`, `tempfile`, `shutil`, `pathlib`, `threading` |
| `apex discuss --json` | 75 | 6 | 279 ms (noisy) | `ctypes`, `pathlib`, `shutil` |
| `apex wave` and every verb of it | 119 | 39: all of `execute/`, nearly all of `core/`, `plan*` | 266 ms | `ctypes`, `tempfile`, `pathlib` |
| `apex model` | 39 | 4 | 119 ms | `subprocess`, `threading` |
| `apex panel` | 123 | 32 | 323 ms | `concurrent.futures`, `logging`, `ctypes` |
| `apex tags ...` | 80 | 15 | 113 ms | `ctypes`, `urllib.parse` |
| `apex walk` | not counted | | 285 ms | `urllib.request`, `http.client`, `email.*` |

- `X/commands/wave.py:82-83` imports twelve modules of `execute/` at the top, so `apex base`, `apex scratch new` and `apex wave list --open` load what `apex wave run` loads.
- `X/sysutil.py:29-32` imports `ctypes` at the top on Windows.
- `X/commands/panel.py:28` imports `execute.run` for `runs_folder` and `running`, and with it the wave runner; `concurrent.futures` is imported at the top and used by `--prs` alone (:264).

## 1. The run of a wave

**Modules**: `X/execute/run.py` (the loop, 1,911 lines, of them about 110 of module text), `relaunch.py` (moves a run into an Orca terminal), `orca.py` (every `orca` call), `spawn.py` (makes and removes a worktree), `X/commands/wave.py` (arguments, exit codes, the record of each step), `X/commands/agent.py` (one agent as an Orca worker).

**Called from outside its own file**

| Module | Functions | Callers |
|---|---|---|
| `run` | `drive` | `commands/wave`, `execute/close` |
| | `runs_folder`, `running` | `commands/panel`, `commands/wave` |
| | `load_state`, `all_states`, `holder`, `steps`, `lock_branch` | `commands/wave`, `close`, `relaunch` (not all by each) |
| | `listing`, `listing_json`, `open_runs`, `keep_reports`, `progress`, `resumable` | `commands/wave` |
| `relaunch` | `wanted`, `run_in_terminal`, `reporting` | `commands/wave` |
| `spawn` | `create`, `remove` | `commands/walk`, `commands/worktree`, `run`; `remove` also `cleanup` |
| `orca` | 30 functions | `run`, `commands/agent`, `commands/worktree`, `commands/walk`, `close`, `cleanup`, `relaunch`, `spawn` |

**Flow of `apex wave run`**: `do_run` (`X/commands/wave.py`) -> `_say_cut` -> `relaunch.wanted`, which may start the same command in an Orca terminal and wait -> `lock_branch` -> `prepare` in process -> `run.drive` -> `Run.execute`: `merge --update`, then per wave `run_jobs` and `merge`, the last one with `--final` -> `finish` (release workers, close the terminal, `cleanup.cleanup`).

**Processes, from the code**

- Every step of the run is a new Python process running `bin/apex` (`Run.call`, `X/execute/run.py:506-508`): `wave merge` (:1560), `wave report` (:1354), `wave fix` (:565), `wave review` (:1622), `wave findings` (:1634, :1637), `wave revert` (:1690), `verify` (:1697). A part of W waves and N tasks with nothing going wrong starts 1 + W + N of them. Each loads the 119 modules above and runs `check_moved`. The run reads back the JSON the step printed, and the step also writes it to `<n>-<step>.json` (`X/commands/wave.py`, `_record`).
- Per worker started, `orca`: `terminal show` (`_check_sender`, :586), `worktree list` (`phase_parent`, :1009), `worktree create`, `worktree show`, `worker-start` (`X/execute/orca.py:280-293`): 5. At its end `worker-read` (one per 200 messages, :363), `worker-release` and `worktree rm`: 3 or more.
- Per worker started, `git`: 2 in `spawn.create` (:24, :50) and 2 in `orca.prepare_worker` (:521). As it settles, `guard.compare`, one more `snapshot` (`run.py:1172`); a read-only seat adds 2 in `guard.stray`.
- While workers run, each turn of the loop (`APEX_RUN_POLL_S`, 5 s) starts one `orca worker-show` per open worker (`Run.poll`), plus one `orca orchestration check` with an orchestrator (`steer`, :609), plus a second while a question waits (`relay`, :671). One worker for 30 minutes is up to 360 starts.
- `relaunch.run_in_terminal`: one `orca terminal show` every 2 s for as long as the run lives (`relaunch.py:45`, `terminal_state`).
- `all_states` asks for the runs folder once itself and once per entry of the folder through `load_state` (`run.py:253-260`, :203-205): 16 starts here for 5 states, and it grows with every run left on disk. `open_runs` (:303) and `panel._states` (`X/commands/panel.py:52`) find the folder once instead; both say why in their text.
- `_say_cut` (`X/commands/wave.py`) and `facts.build` compare part folders through `facts._same`, which calls `plan_step.resolve` on both sides for each run (`X/execute/facts.py:38-44`). When the folder is still there each call is a `plan_root` of 3 or 4 starts more.
- `apex agent wait`: per turn of 5 s one `worker-show`, one `dispatch-show` and, with a sender, one `check` (`X/commands/agent.py`, `wait` and `_question`).

**Facts worth a line**

- `spawn_state(args, top, ...)` never reads `top` (`run.py:1786`); `finish(r, st, folder, ...)` never reads `folder` (:1881).
- A run's `state.json` is opened by its own code in 13 places of 6 modules: `panel.py:59`; `cleanup.py:209, 217, 262, 281`; `cost.py:138`; `integrate.py:323, 447`; `report.py:150, 228, 366`; `run.py:205, 313`. It is written in `run.py:427` and `cleanup.py` (`retire`).

**Tests**: `test_wave_run_core`, `_faults`, `_resume`, `_signals`, `_spawn`, `_steer`, `_terminal`, `_ci`, `_redbase`, `test_wave_liveness`, `test_spawn`, `test_council_seat`, `test_progress_encoding`, `test_worker_settings_link`, on `wave_run_world.py` (348 lines) and `fake_orca.py` (771).

- A `World` is a real git repository with a linked worktree, plus a stand-in `orca` that is a Python script: on Windows an `.exe` launcher that starts Python (`tests/helpers.py`, `stub`), so every `orca` call of a run under test is one Python start or more.
- `World.run` starts a real `bin/apex wave run`, which starts its own steps as processes: 153 such call sites over all test files.
- `helpers.time_scale` starts 5 Python processes when `wave_run_world` is imported, to size the time limits.

## 2. What a wave leaves is judged

**Modules**: `X/execute/integrate.py` (merge, quick checks, gate, revert, summary), `report.py` (an executor's report), `review.py` (briefs of a review pass, its findings), `brief.py` (the text of every brief), `base.py` (git helpers, step 0 of an agent), `facts.py` (what a part left), `close.py` (the close of a phase), `cost.py` (tokens and price).

**Called from outside its own file**

- `integrate`: `integrate`, `fix_round`, `revert`, `run_summary` by `commands/wave`; `wave_fix_brief`, `update_base` by `run`; `fill_base` by `prepare` and `review`; and six private ones, `_diff_names`, `_committed`, `_changed`, `_owner_dir`, `_resolve_part` by `review`, `_kept` by `facts`, plus `named`, `note_kind`, `previous_report` by `review`.
- `report`: `judge` by `commands/wave`; `read_report_json`, `one_line`, `_said` by `run`; `match_reply`, `read_report`, `norm_path`, `outside_problem` by `review`; `recorded_file` by `facts`.
- `review`: `review`, `findings` by `commands/wave`; `parcel` by `close`.
- `brief`: 15 functions, by `prepare`, `integrate` and `review`; `finding_problems` also by `commands/walk`.
- `cost`: `phase_cost`, `block` by `commands/wave`; `phase_cost`, `price`, `projects_dir`, `_plan_path`, `_folder_tokens` by `commands/panel`.
- `base`: `git`, `out`, `WaveError`, `require_top` by nearly all of `execute/`.

**Processes, from the code**

- `apex wave merge` of B branches: about 18 `git` starts whatever B is, then 8 or 9 per branch and one `orca worktree rm`. Inside the loop over merged branches `verify.default_names` (2 starts, the same answer) is asked per branch (`integrate.py:572`).
- With `--final`: `verify.verify` again reads the top level, HEAD, configuration, status and default branch; then `ci_gate.run`: 4 `git`, `gh` for the repository, `git push`, `gh` for the pull request, and 2 `gh` every 15 s until CI ends (`X/core/ci_gate.py:43`, :284 on).
- `apex wave report`: about 16 `git` in the plain case; 8 more when a changed file is outside the task's list (`_catalogues` loads the tag catalogue at two refs, 3 starts each, `report.py:350`).
- `apex wave review`: `parcel` is 3 starts for the catalogue and 9 for `_changed`; then each seat runs `_changed` and `_diff_names` for itself (`review.py:203-206`), 10 starts. In a first pass every seat has the same start and end, so the commands are the same ones.
- `apex wave findings`: one `git check-ignore` per finding to count them against the threshold (`review.py:495`), then one per finding again to route them (:372), a Python loop and not one call over `--stdin`.
- `apex wave close` starts `bin/apex` as a process up to three times: `tags label`, `tags record --post`, `tags arm` (`close.py:255`, :348, :359, :365), each of which loads the catalogue and the diff again.
- Every row of an audit file costs 4 `git` starts before it is written when the folder is under `.apex/` (`state._refuse_old_copy`, `X/state.py:276-287`: `main_checkout` and `docs_branch`), and a `stage` row a fifth for HEAD (:633).
- `apex wave cost` starts few processes and reads files: every transcript of every worker's folder, line by line (`cost.py:61-82`, :156-166).
- `apex wave --run R` reads, and also writes a numbered record into the run's folder at every call (`X/commands/wave.py`, end of `do_step`); `--facts` writes nothing.

**Tests**: `test_wave_integrate` (1,640 lines), `test_wave_review` (1,484), `test_wave_report`, `test_wave_brief`, `test_wave_facts`, `test_close_loop`, `test_close_record`, `test_wave_cost`, `test_cost`, `test_cost_orchestrator`, `test_cost_workers`, `test_single_writer`.

- `test_wave_integrate`, `_review`, `_report`, `_brief` and both `test_close_*` start real repositories and run `bin/apex` as a process through `runner(root)` (`tests/test_wave_prepare.py:57`); the close and some of the review also run the whole fake-orca world.
- The three `test_cost*` files but `test_wave_cost` start no process: they call `cost` on planted files.
- `test_single_writer` reads the source with Python's `ast`: only `integrate.py` may run `git merge` or `git revert`, only `ci_gate.py` may `git push`.

## 3. The state, the settings and the documents

**Modules**: `X/state.py` (folders, session file, audit file), `X/config.py` (the one reader of `.claude/apex.json`), `X/layout.py` (the naming rule of `.apex/`), `X/docs_branch.py` (where the documents are kept), `X/core/stages.py` (the stage machine, from `data/stages.json`), `X/commands/state.py`, `discuss.py`, `stage.py`, `rounds.py`, `docs_branch.py`, `model.py`.

**Called from outside its own file**

- `state`: 39 functions and `StateError`, which 19 files name. Most used: `phase_paths` (11 modules), `subphases` (8), `last_stage`, `read_rows` and `plan_root` (5 or 6 each).
- `config`: `load` by 19 modules, `main_checkout` by 12, `apex_dir` by 11.
- `commands/state.py` is a library for two other commands: `commands/worktree.py` uses `phase_branch`, `worktree_name`, `branch_holder`, `part_repos`, `_subproject_of`; `commands/docs_branch.py` uses `docs_files`, `_publishable`, `_default_branch`.
- **No caller**: `X/layout.py`. `grep -rn "layout" lib bin gate` finds only comments and its own file; `docs/agent-guide.md:71` says "No command runs it". Only `tests/test_close_record.py:32` and `tests/test_state_cli.py:47` import it.
- `X/util.py` (19 lines) and `X/textopts.py` (92) are shared helpers: `env_seconds` has 7 callers, `nonblank` 3, `textopts.expand` 4.

**Flow and processes**

- `apex session --json` (20 measured): `check_moved` 4; `cmd_resolve`: `read_session` 2, `state.resolve` 10; `summary` 2 and `part_repos` 2 for the same configuration. With a phase bound, in a project with `project.repos`, `part_repos` adds per part 2 for the default branch and 1 for `git worktree list` (`X/commands/state.py:65-108`).
- `apex phase list`, `phase new`, `heal new` and `milestone new` call `_pull_default` first (`X/commands/state.py:389`). In a project that keeps its documents on origin and has nothing new there, that is about 23 starts more, from the code, of them 3 over the network: `git ls-remote` and two `git fetch` (`X/docs_branch.py:96-111`).
- `apex docs commit` on a documents branch: about 49 `git` starts for one try with no new file, from the code, 7 over the network. `disagreement`, with its three network calls, runs once before the commit (`X/commands/state.py:345`) and once per push try inside `_publish` (:460).
- On the default branch instead, `_publish` runs one `git diff-tree` per unpushed commit (:470).
- A new, untracked document adds a scratch repository: `git init` and `git check-ignore` in a temporary folder (`_ignored`, :250-272).
- `git worktree list --porcelain` is parsed in three places: `X/commands/state.py:65`, `X/docs_branch.py:77`, `X/execute/cleanup.py:62`.

**Tests**: `test_state` (983 lines), `test_state_cli` (1,703), `test_state_crlf`, `test_config`, `test_docs_branch` (1,040), `test_discuss`, `test_stages`, `test_rounds`, `test_model`, `test_session_summary`, `test_team_scenario`, `test_team_gate_paths`, `test_apex_dir`, `test_text_files`.

- `test_state` is the file most tied to the module: 263 call sites of apex functions and 20 replaced attributes. `test_state_cli` has 203 call sites of commands and about 106 of `git`, 28 toy repositories, and runs in process (`helpers.inproc_runner`) as well as as a process.
- `test_docs_branch` and `test_team_scenario` build a bare remote and several clones; `test_docs_branch` also runs a local HTTP server (`:921`).
- `test_config` makes 17 toy repositories and 45 calls of the module.

## 4. The checkouts and the machine

**Modules**: `X/execute/prepare.py` (everything that may refuse a run), `worktree_setup.py` (runs `project.worktree_setup`), `cleanup.py` (removes what a run left), `guard.py` (watches the shared git setup), `X/sysutil.py` (the only module with calls into Windows), `X/commands/worktree.py`.

**Called from outside its own file**

- `prepare`: `prepare`, `NotRun`, `RedBase`, `need_orca` by `commands/wave`; and five private ones by `close`: `_security_why` (also `review`), `_run_id`, `_model`, `_apart`, `_cap`.
- `worktree_setup`: `run` by `commands/wave`, `commands/walk`, `prepare`, `integrate`.
- `cleanup`: `cleanup`, `recorded_of` by `commands/wave` and `run`; `retire`, `_refuse_live` by `commands/wave`; `base_of`, `worktrees`, `lock_state`, `pid_of`, `remove`, `records` by `integrate`; `lock_path`, `branch_locked` by `run`.
- `guard`: `snapshot`, `compare`, `stray` by `run` and `commands/worktree`.
- `sysutil`: 16 functions with a caller in the code. **No caller outside tests**: `sysutil.lock` (:38; the code uses `try_lock` and `wait_lock`; found by `grep -rn "sysutil\.lock("`, only `tests/test_sysutil.py`) and `sysutil.is_private` (:345; only `tests/test_sysutil.py:308` and `tests/fake_orca.py:627`), and with it the Windows part only it uses: `_win_only_user`, `_win_dacl_sddl`, `_sddl_private`, `_sddl_aces`, `_win_sid_text`.

**Processes, from the code**

- `apex wave new`: about 28 `git` starts before any check. `_done`, a `git log` of the whole branch, runs up to three times with the same arguments (`prepare.py`: for the ignored files, for the last note, for `done` in the result). Then CI is asked through `gh`, every 15 s while it runs; or the recipe runs here, each check one `git rev-parse --is-inside-work-tree` and one shell (`X/core/verify.py:79`, :138).
- `apex base` (step 0 of every executor): `toplevel`, `linked`, HEAD, then `worktree_setup.run`, `config.setup_commands` and `clear_failure`: 8 `git` with no setup configured, 11 with one already done, plus one shell per setup command when the marker does not vouch for the worktree.
- `worktree_setup.run`: 4 `git` to say "already done"; 7 when it runs.
- `apex wave remove`: 3 to 6 `git` per worktree and one `orca worktree rm`; `cleanup.cleanup` runs one loop, never in parallel.
- `guard.snapshot` asks each default ref twice when it exists (`guard.py:83`: once in the condition, once for the value).
- `apex worktree phase`: per repository `git rev-parse`, `git worktree list` twice (in `part_repos` and in `cmd_phase`), then Orca or `git worktree add`.

**Tests**: `test_wave_prepare` (1,257 lines), `test_worktree_setup` (986), `test_worktree_cli`, `test_sysutil`, `test_spawn_cleanup`, `test_guard`, `test_guard_stray_mode`; parts of `test_wave_integrate`.

- `test_wave_prepare.Scene` (a repository, a linked worktree, the plan of a part) is the base of 19 other files of `tests/`.
- `test_worktree_setup` has 75 command call sites, many in process, 13 module calls and 16 replaced attributes; it plants child processes and kills them. `test_sysutil` starts processes to test the groups and jobs.
- On Windows and macOS CI runs six files only: `test_sysutil`, `test_state`, `test_entry`, `test_spawn_cleanup`, `test_harness_neutral`, `test_worker_settings_link` (`.github/workflows/checks.yml:145`).

## 5. The plan, the sidebar's data and the walk

**Modules**: `X/plan.py` (reads and checks plan files; no git, no configuration), `X/plan_form.py` (the checks that need the configuration or git), `X/plan_step.py` (the brief and the status of each step), `X/commands/plan.py`, `panel.py`, `walk.py`, `bin/apex`, `X/routes.py`.

**Called from outside its own file**

- `plan`: `load_plan` by 6 modules, `PlanError` by 9; private ones used elsewhere: `_tasks_of`, `_body`, `_premortem_problems`, `_postmortem_problems` by `plan_form`, `_norm` by `brief`, `prepare`, `plan_form`, `_overlap` by `brief`, `_clashes` by `prepare` and `report`.
- `plan_form`: `check` by `plan.check_phase`, which imports it inside the function since the two import each other; `part_repo`, `protected_paths`, `protected_glob` by `prepare`, `integrate`, `commands/state`.
- `plan_step`: `resolve` by 6 modules, the rest by `commands/plan`.
- `routes`: `route`, `refusal`, `objects`, `about_plans` by `bin/apex` (a string search in `lib/` alone misses it); `shown` by `commands/state` and `commands/wave`.

**Processes**

- `apex panel`: 25 measured with nothing bound. The Orca plugin runs it every 5 s and on each workspace or agent event, and `apex panel --cost --prs` every 30 s (`orca/src/worker.ts:10-11`, :198). `_states` finds the runs folder once, but `_phase`, `_roadmap`, `_phase_info`, `summary`, `_activity` and `running` each ask the home of the repository again.
- `--prs`: `git remote get-url`, one `gh pr list`, then per pull request of the phase one `git` and 3 `gh` or more, up to 6 pull requests at once (`X/commands/panel.py:251-265`, `X/commands/pr.py:226`).
- `apex plan lint`: the configuration and the main checkout once each (kept by `plan_form._Form`), then `tags.load` (3 starts) per plan file whose tasks carry tags, in a loop (`plan_form.py:353`).
- `apex plan status <dir>`: `_step_word` calls `status` per step, and each resolves the folder and loads the configuration again (`plan_step.py`, `chain`).
- `apex walk start`: `mise which` and `agent-browser --version` to find the driver, `orca worktree list` and `worktree create`, the project's `up` command, then one driver process per action: open, one per cookie, open, wait, close (`X/commands/walk.py`, `_probe`). `apex walk browser` is one Python start and one driver start per action of a walker, and 4 or more driver starts on a session's first call (`_begin`).

**Tests**: `test_plan`, `test_plan_cli`, `test_plan_form`, `test_panel`, `test_walk`, `test_cli`, `test_entry`, `test_harness_neutral`, `test_agent_guide`, `test_skill_descriptions`.

- `test_plan*` mostly call the module on written files; `test_plan_cli` runs in process.
- `test_walk` starts a fake `agent-browser` (a Python script, `tests/fake_agent_browser.py`) and a local HTTP server.
- `test_cli` and `test_entry` copy the package and run `bin/apex` and `bin/apex.cmd` as programs.

## 6. The checks and the gate

**Modules**: `X/core/verify.py` (runs the checks at a commit), `ci_gate.py` (GitHub CI as the gate), `evidence.py` (the recipe), `gh.py` (the one `gh api` caller of the package), `arm.py` (auto-merge), `record.py` (the review record), `tags.py` (catalogue and severity), `trusted.py` (edits to what the checks run), `globs.py`, `reach.py` (importers, hook commands), `rounds.py`, `stages.py`; `X/commands/tags.py`, `verify.py`, `pr.py`; `gate/review_gate.py`; `.github/workflows/checks.yml`, `ci.yml`, `review-gate.yml`.

**Called from outside its own file**

- `gate/review_gate.py:45` imports `core.record`, `core.tags` and `core.trusted`, and through them `core.globs`: those four and `data/tags.default.json` are what the gate runs.
- `tags`: `load`, `classify`, `line`, `rank`, `owner_merges`, `changed` by `commands/tags`, `arm`, `close`, `report`, `review`, `plan_step`, `plan_form`, `run` and the gate.
- `reach`: by `commands/tags` (`tags audit`) alone. `arm`: by `commands/tags` alone.
- `ci_gate`: two private ones are used elsewhere, `_git` by `integrate` and `_repo` by `commands/verify`. `pr`: `_passed` and `_held` by `commands/panel`.
- **No caller at all, tests included**: `evaluate` in `gate/review_gate.py:87`; `run` calls `evaluate_head` (`grep -rn "evaluate("` over `lib bin gate tests` finds only the definition).

**Processes, from the code**

| Command | `git` | `gh` |
|---|---|---|
| `apex tags check` | 7 or 8 (measured) | 0 |
| `apex tags label --pr N` | about 12: the catalogue is loaded twice (`_parcel`, then `_label`) | 1 per 100 labels, 1 for the PR when the severity is the owner's, 1 to add, 1 per label removed (loop) |
| `apex tags record --post` | about 10 | files, comments, post: 3 or more |
| `apex tags arm --pr N` | 3 | 7 when it arms: PR, repository, rules, catalogue, files, status, mutation |
| `apex tags sync --apply` | about 8 | 1 per 100 labels, then 1 per missing label (loop) |
| `apex pr status N` | 1 | 3: GraphQL (1 more per 100 checks), rules, branch |
| `apex pr wait N` | the same per turn, every 30 s, up to 1,500 s (`pr.py:46-47`) | the same, and at the end the comment |
| `apex verify` | about 18 with `--dir` of a phase, 24 without (the session's phase is looked up), and 2 starts per check | 0; with `--pr` 3 or more |

- `gh.retry` runs a read up to 3 times with a pause of 2 s, then 4 s (`X/core/gh.py:70-83`).
- The gate script starts `gh` through its own helper (`gate/review_gate.py:121`), not `core/gh.py`.
- `git` has a wrapper of its own in eight modules: `X/config.py:86`, `X/state.py:64`, `X/execute/base.py:32`, `X/core/tags.py:120`, `X/core/reach.py:25`, `X/core/verify.py:196`, `X/core/ci_gate.py:48`, `X/commands/docs_branch.py:25`; `X/docs_branch.py:55` (network calls) is a ninth, `X/commands/tags.py:116` and `X/commands/state.py:303` have one inside a function, and `commands/tags`, `commands/panel`, `commands/state`, `core/gh` and `plan_step` also call `subprocess.run(["git", ...])` directly. They differ in the exception raised, the time limit, the encoding (`tags.py:90`, :117, :140, `panel.py:69`, `gh.py:134` name none, so the locale's applies) and whether git may ask for a password.

**Tests**: `test_verify`, `test_ci_gate`, `test_evidence`, `test_gh`, `test_tags`, `test_tags_cli`, `_label`, `_sync`, `_arm`, `_audit`, `test_record`, `test_trusted`, `test_review_gate`, `test_pr`, `test_workflows`, `test_gitattributes`.

- `test_record`, `test_trusted`, `test_evidence` and most of `test_tags` call pure functions. `test_gh`, `test_pr`, `test_ci_gate` and `test_tags_arm` put a fake `gh` (a Python script) on PATH.
- `test_review_gate` executes the source of `gate/review_gate.py` inside Python with a fake API (`:51`).
- CI runs every file one after the other in three shards on Linux (`checks.yml:71-119`).

## 7. The texts that steer agents

| Part | Files | Size |
|---|---|---|
| `skills/` | 10 `SKILL.md`, with references beside some | the ten: 69 KB |
| `agents/` | 12 roles and `render.py` (84 lines of Python) | 80 KB |
| `playbooks/` | 3 | 20 KB |
| `templates/` | 15, copied into `.apex/` by `X/state.py` (`_read_template`) or read by an agent | 13 KB |
| `data/executor-brief.md` | read by `X/execute/brief.py` | 1 KB |
| `docs/agent-guide.md` | one | 66 KB |

- The code reads some of them at run time: `orca.agent_body` puts `agents/<role>.md` whole into the spec of a worker (`X/execute/orca.py:422`); `config.ROLES` names the roles.
- `agents/render.py` writes the roles in the form of Codex and agy; no command calls it, `docs/agent-guide.md` gives the line to run.
- **Tests that pin text**: `test_agent_guide` (a `### apex <object>` section per object, every stage, file and key named), `test_skill_descriptions`, `test_harness_neutral` (no harness variable in a text, planted modules never imported).

## 8. The sidebar and the web page

- **`orca/`**, the Orca plugin: `src/worker.ts` (232 lines: polls `apex panel`, runs the owner's actions), `src/run.ts` (101: finds Python and `gh`, starts them), `src/model.ts` (261: from JSON to what is shown), `src/protocol.ts`, three test files, and `panel/`, the committed bundle.
- **`orca-ui/`**: the React source of the panel, 733 lines in `src/`, built by `build.mjs` into `orca/panel/`; `npm run check` fails on a stale bundle (`docs/agent-guide.md`, "Orca plugin").
- **`apps/webpage/`**: an Astro site with its own `package.json`; no code of apex reads it (`AGENTS.md`, Layout). Its largest code files are `src/way.ts` (366) and `src/scripts/ascii.ts` (312).
- **Processes**: the worker probes Python once (`run.ts`, `runs`), then starts one Python per refresh, and `gh` for a re-run of the gate or a merge.
- **Tests**: `orca plugin test` for the worker, which starts no process (its runner is replaced); the site is built and its links checked in CI only when it changed (`checks.yml`, jobs `changes` and `site`). No Python test covers either.

## The tests as a whole

- 73 test files and 4 shared ones (`helpers.py`, `wave_run_world.py`, `fake_orca.py`, `fake_agent_browser.py`), 33,286 lines. Each is a script of its own, with no test runner of apex's.
- Test files import each other: `test_wave_prepare` by 19, `test_close_record`, `test_wave_integrate` and `test_wave_review` by one or more. Importing one runs its top level.
- `helpers.toy_repo` keeps one repository per content and copies it (`tests/helpers.py`), so `git init` is not repeated inside a file; it is between files.
- `helpers.inproc_runner` calls `main` of `bin/apex` inside the test's process instead of starting Python. Six files mention it: `test_council_seat`, `test_harness_neutral`, `test_plan_cli`, `test_state_cli`, `test_wave_report`, `test_worktree_setup`. The others start a process per command.

## Facts for a rewrite in another language

**What depends on Python itself**

- No package from outside the standard library: every import in `lib/`, `gate/` and `bin/apex` is `apex` or standard. The floor is 3.11, checked in CI by importing every module (`checks.yml`, `python_floor`).
- `bin/apex` is a shell script and a Python file at once (line 2); it takes itself off `sys.path` and binds the package by its path (`bin/apex:20-47`).
- `X/core/reach.py` parses the project's own Python files with Python's `ast` to count importers (`fan_in`), for `apex tags audit`.
- Standard modules by the number of files that import them: `os` 47, `json` 37, `re` 37, `sys` 24, `subprocess` 22, `time` 13, `tempfile`, `pathlib` and `urllib` 6 each, `shutil` and `hashlib` 5 each, `signal` 4, `threading`, `contextlib`, `functools`, `posixpath` 3 each, `ctypes`, `argparse`, `glob`, `shlex`, `uuid`, `datetime`, `errno` 2 each; one file each: `difflib`, `ast`, `select`, `fcntl`, `msvcrt`, `weakref`, `concurrent.futures`, `string`, `secrets`, `copy`, `io`, `base64`, `binascii`, `itertools`, `importlib`.
- 162 calls of `re` functions; 12 of the patterns use a look-ahead or look-behind, which the RE2 family (Go's `regexp`, Rust's `regex`) does not have: `plan_form.py:45`, `state.py:52`, `sysutil.py:369`, `commands/state.py:239`, `core/trusted.py:117, 123`, `execute/close.py:116`, `facts.py:33, 61`, `integrate.py:83`, `report.py:182`, `run.py:1874`.
- Plan files are JSON between two `---` lines, so no YAML reader is needed (`X/plan.py:4-6`).
- `KeyboardInterrupt` raised from a signal handler is how a run is paused (`run.py`, `drive`; `worktree_setup.py`, `_interrupt`).

**What talks to the system directly**

| Matter | POSIX | Windows | Where |
|---|---|---|---|
| File lock | `fcntl.flock` | `msvcrt.locking` | `sysutil.py:81-96` |
| Append in one write | `O_APPEND` | `CreateFileW` with append access alone | :99-114 |
| Is a pid alive | signal 0, and `/proc` or `ps` for a zombie | `OpenProcess`, `WaitForSingleObject` | :117-195, `_win_pid_alive` |
| When a process started | `/proc/<pid>/stat`, else `ps -o etime=` | `GetProcessTimes` | :138-176 |
| Group of processes | new session, `killpg(SIGKILL)` | process started suspended, put in a job object, `NtResumeProcess`, `TerminateJobObject` | :197-262 |
| Wait without reaping | `os.waitid(WNOWAIT)`, `kqueue` on macOS | `proc.wait` | `worktree_setup.py:235-280` |
| Descendants outside the group | walk of `/proc` (Linux) | none, the job holds them | `worktree_setup.py:189-232` |
| Leftover processes of a worktree | `/proc/*/cwd` (Linux only) | none | `cleanup.py`, `leftover` |
| File only the user reads | mode 0600 | protected ACL through `advapi32` | `sysutil.py:400-432`, `_create_private` |
| Rename over an open file | `os.replace` | the same, tried 5 times | `replace`, `read_json` |
| Shell of a project's command | `bash`, else `/bin/sh` | Git's `bash.exe`, found from `git.exe`; `MSYS_NO_PATHCONV=1` | :314-342 |
| Program lookup | PATH, absolute folders only | the same, `.exe` and `.com` only | :271-311 |
| Signals of a run | SIGINT, SIGTERM, SIGHUP | the console's Ctrl-C | `run.py`, `drive` |
| Command typed into a terminal | `sh <folder>/run.sh` | a PowerShell line | `relaunch.py:80-105` |

**What programs outside expect**

- `plasma-plugin.json`: `catalogue` is `["bin/apex", "tags", "list", "--json"]` and `busy` is `["bin/apex", "wave", "list", "--open"]`. plasma's own text says of both that the first word "is a Python file" of the plugin, run in the project's folder with a limit of 30 s for `busy` (plasma's `plasma/plugins.py`, module text). `catalogue` must print `{source, catalogue: {tags: {<name>: {paths}}}}`; `busy` one line per open run, or nothing.
- The same file's `gate`: `workflow`, `script` (`gate/review_gate.py`), `catalogue` (`data/tags.default.json`), `lib` (`lib`).
- `.github/workflows/review-gate.yml`: a guarded repository calls it pinned to a commit; it checks out only `gate`, `lib` and `data` of apex and runs `python3 engine/gate/review_gate.py`, or `python3 repo/gate/review_gate.py` for apex itself, with `GH_TOKEN`, `REPO`, `PR` and `GATE_REPO` in the environment. It installs nothing first: it relies on the `python3`, `git` and `gh` of GitHub's runner. The status name `Review gate` and the text `<severity> [<tags>]: ...` are read back by `X/core/arm.py`, `X/commands/pr.py` and `panel.py`.
- `permissions.json` (schema 1): three `allow` rules, for `gh pr edit`, `git worktree remove` and `git branch -D apex/*`; none names Python or `bin/apex`.
- The Orca plugin starts `python bin/apex panel [--cost] [--prs]` and `tags arm --pr N`: it looks for `bin/apex` beside its folder and for `python`, `py -3` or `python3` on PATH, else for `apex` on PATH (`orca/src/run.ts`, `apexCommand`); an `apex.cmd` it cannot start. It reads the JSON of `apex panel`, whose shape is `orca/src/protocol.ts`.
- Skills and agents call the bare command `apex` and `apex path <file>`; `agents/render.py` is called as `python3 "$(apex path agents/render.py)"`.
- apex starts itself as `[sys.executable, bin/apex, ...]` in `run.py:507`, `close.py:256` and `relaunch.py` (the typed command).
- Files other sessions and versions read: `<git common dir>/apex/` with `sessions/<id>.json`, `runs/<run>/state.json`, `runs/<run>/<n>-<step>.json`, `runs/.lock-<hash>`, `gate.lock`, `seats/`; `audit.tsv` in each phase; the trailers `Apex-Run`, `Apex-Task` and `Apex-Finding` in commits; the markers in pull request comments.

**How much of the tests is tied to Python** (static count of call sites, not of calls made)

| Way a test reaches apex | Call sites |
|---|---|
| A command of `bin/apex` by its words, as a process or in process | about 641, and 153 more of `World.run`, which starts a run |
| A function or class of a module of `lib/apex`, imported | about 1,010 |
| An attribute of a module replaced by the test | 165 |

| Test files that ... | Files | Lines |
|---|---|---|
| only run commands | 8 | 1,994 |
| only call imported modules | 17 | 3,673 |
| do both | 40 | 23,704 |
| do neither by this count (they read files, copy the package, run the gate's source, or go through another test file) | 8 | 2,158 |

- 62 of the 77 files under `tests/` import at least one module of apex; for some it is only `sysutil` or `state`, used as a helper of the test itself.
- `test_single_writer` and `test_apex_dir` read apex's source with Python's `ast`.
- The stand-ins for `orca`, `gh` and `agent-browser` are Python scripts; `fake_orca.py` imports `apex.sysutil` for its lock. On Windows they become `.exe` files through a launcher that ships inside `pip` (`tests/helpers.py`, `stub`).

## Files read

- Whole or nearly: `bin/apex`, `bin/apex.cmd`, `plasma-plugin.json`, `permissions.json`; `X/routes.py`, `sysutil.py`, `config.py`, `state.py`, `docs_branch.py`, `util.py`; `X/commands/state.py`, `wave.py`, `panel.py`, `discuss.py`, `model.py`, `tags.py`, `verify.py`, `walk.py`, `worktree.py`, `agent.py`, `rounds.py`, `stage.py`; `X/execute/run.py` (but :690-820 and :837-876), `orca.py`, `relaunch.py`, `spawn.py`, `guard.py`, `base.py`, `cleanup.py`, `worktree_setup.py`, `integrate.py`, `prepare.py`, `close.py`; `X/core/verify.py`, `ci_gate.py`, `gh.py`, `arm.py`; `gate/review_gate.py`; `.github/workflows/review-gate.yml`; `orca/src/run.ts`; `tests/helpers.py`.
- In part: `X/plan.py`, `plan_form.py`, `plan_step.py`, `layout.py`, `textopts.py`; `X/commands/pr.py`, `plan.py`, `docs_branch.py`; `X/execute/review.py`, `report.py`, `facts.py`, `cost.py`; `X/core/tags.py`, `trusted.py`, `reach.py`, `evidence.py`, `rounds.py`, `stages.py`; `docs/agent-guide.md`; `.github/workflows/checks.yml`; `.github/tags.json`; `orca/orca-plugin.json`, `orca/src/worker.ts`; `tests/wave_run_world.py`, `fake_orca.py`, the heads of 13 test files; plasma's `plasma/plugins.py`.
- Read only by script (names, imports, call sites): the other test files, `X/execute/brief.py`, `X/core/record.py`, `X/core/globs.py`.
- By name and size only: `skills/`, `agents/`, `playbooks/`, `templates/`, `orca-ui/`, `apps/webpage/`.

## Limits

- **In**: the working folder, `.claude/apex.json`, `.apex/`, git, `gh`, `orca`, `agent-browser`, `mise`, the environment (`APEX_*`, the session variables of the three harnesses, `CLAUDE_CONFIG_DIR`, `ORCA_TERMINAL_HANDLE`).
- **Out**: `.apex/` and its branch, `<git common dir>/apex/`, worktrees and branches, commits with trailers, pull requests, labels, statuses and comments on GitHub, workers and terminals in Orca, one JSON or one line on stdout with an exit code.

## Unproven

- The counts marked "from the code" were not run: the commands write, use the network or need Orca. "About" means that branches of the code (a workspace with nested repositories, a missing `origin/HEAD`, a setup command) move the number by a few.
- No test file was run, so what each costs in seconds, and how many processes it really starts, is not here; the table of call sites is static, and a call site in a loop counts once.
- The count of command call sites finds calls whose first or second argument is a literal object name (`"wave"`, `"phase"`); a wrapper that adds the words itself is missed. `test_wave_brief` and `test_team_scenario` run commands that way and are counted as "neither".
- `apex phase list` was measured with its pull switched off, since the pull may move the documents checkout.
- The commands were measured with no phase bound; a bound phase, more parts and more runs on disk add starts.
- The import times come from a busy machine, best of 3; the ones of `discuss`, `walk` and `panel` are surely too high next to `state`.
- "No caller" means no name match in `lib`, `bin`, `gate`, `orca` or the texts of `skills`, `agents`, `playbooks` and `docs`, with `routes.py` and the import by string in `bin/apex:101` looked at. Use from another repository was looked for only in plasma's `plasma/` and `scripts/sync/`.
