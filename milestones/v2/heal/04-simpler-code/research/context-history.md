# Why the code is as it is: the history of the eight areas

Read on 2026-12-28 at `0da5b10` of the default branch. Facts only; nothing here is a proposal.

**How to read the numbers.** `apex 40` is a pull request of this repository, `plasma 245` one of plasma's repository. Most of apex was built there, as fwx (11-09 to 12-18), and moved here later, so an area's reasons are often a plasma number. `apex 38` is the rename and is left out of every count. "Changed by" comes from the merge diffs, mapped to the functions that exist today; the three squashed pull requests (plasma 410, 411, 416) are in. Paths without a folder are under `lib/apex/`. ADRs are plasma's, `adr/NNNN` on its `apex-docs` branch.

**Two corrections to the plan's counts.** GitHub lists 65 merged pull requests, not 79: numbers 1 to 85 are shared with the issues (`gh pr list --state merged`). And before the nine repairs the plan names for area 1, `execute/run.py` had already been changed by 23 plasma pull requests; here 11 changed it: 15, 19, 20, 21, 22, 25, 44, 49, 62, 63, 66. (56 and 61 are in the area, not in that file.)

## Across the areas

### Files changed most often

| File | Lines now | plasma | apex | Which here |
|---|---|---|---|---|
| `routes.py` | 172 | 31 | 8 | 18, 21, 23, 25, 28, 60, 61, 66 |
| `execute/run.py` | 1,911 | 23 | 11 | above |
| `commands/wave.py` | 589 | 22 | 10 | 15, 18, 20, 21, 23, 25, 27, 56, 62, 66 |
| `execute/review.py` | 553 | 17 | 11 | 13, 20, 21, 22, 23, 25, 28, 40, 44, 64, 68 |
| `config.py` | 477 | 20 | 8 | 21, 23, 25, 50, 53, 57, 66, 68 |
| `execute/prepare.py` | 603 | 23 | 4 | 9, 19, 21, 23 |
| `execute/integrate.py` | 802 | 18 | 7 | 13, 19, 20, 23, 25, 56, 62 |
| `commands/state.py` | 573 | 15 | 9 | 23, 25, 40, 50, 53, 57, 60, 65, 71 |
| `commands/tags.py` | 461 | 3 | 9 | 23, 27, 28, 40, 42, 44, 49, 64, 68 |

### How the size moved (lines, with comments)

| File | plasma 245 | plasma 424 | plasma 431 | apex 15 | apex 23 | apex 40 | now |
|---|---|---|---|---|---|---|---|
| `execute/run.py` | 613 | 1,181 | 1,498 | 1,695 | 1,790 | 1,790 | 1,911 |
| `execute/orca.py` | 217 | 408 | 471 | 486 | 498 | 498 | 542 |
| `execute/integrate.py` | 498 | 692 | 749 | 805 | 796 | 796 | 802 |
| `execute/report.py` | 270 | 341 | 342 | 487 | 489 | 489 | 488 |
| `core/trusted.py` | 291 | 305 | 305 | 305 | 363 | 165 | 159 |
| `commands/state.py` | 284 | 495 | 495 | 495 | 593 | 553 | 573 |

`run.py` doubled between plasma 245 and 424 and grew by 317 lines in plasma 431 alone. `trusted.py` is the one file a pull request cut by half (apex 40).

### What the run records say was ever used

Counted in the 110 run states of the plasma and apex repositories on one machine (105 + 5, the newest from 12-26). 27 of them started on 12-22 or later, so a path built on 12-24 has had few chances.

| Path in the code | Built by | Runs that met it |
|---|---|---|
| Second seat falls back to Claude (`fall_back`) | plasma 369, apex 22 | 23 |
| `--fix` run | before the import | 33 |
| Question relayed (`relay`) / kept for a later attempt (`qa`) | apex 15 | 6 / 3 |
| CI after a wave: green / red / carried / lost | plasma 431 | 5 / 4 / 1 / 1 |
| Stall told (15 minutes quiet) | plasma 371 | 4 |
| Read-only seat left changes (`strays`) | plasma 411 | 2 |
| Report sent back to the same worker (`repaired`) | plasma 431 | 1 |
| Worker paused and sent on (`paused`) | plasma 411, apex 22 | 1 |
| Cut start started again (`restarts`) | apex 49 | 0 |
| Failed start that left something open (`start_failed`) | apex 63 | 0 |
| Wave-CI fixer that gave up (`gave_up`, `wave-ci-uncured`) | apex 15, 25 | 0 |
| Red base the part made (`base_fix`) | plasma 431 | 0 |
| A wave marked `serial`; `--revert` | before the import | 0; 0 |
| `--plane factory` | before the import | 0 |

A zero is "not in these states", not "cannot happen".

### Where a text and the code disagree

Both are quoted; neither is picked.

1. **Systems.** ADR 0005: "fwx stays Linux-only". `docs/agent-guide.md:223`: "apex runs on Linux, Windows and macOS". plasma 364 did the port; no ADR replaces 0005.
2. **Log tails.** ADR 0006, amendment: a red verdict starts a fixer "with the failing steps' log tails". apex 19 deleted them; the brief gives `gh run view ... --log-failed` (`execute/brief.py:289`).
3. **Reuse at the close.** `execute/close.py:7`: a phase of one part whose review covered the head: "that review stands". `execute/close.py:205`: "A part's own run reviews nothing (it ends at its gate), so it has no review to reuse." plasma 424 removed that path.
4. **Who pushes and rebases.** `execute/integrate.py:3`: "nothing in lib/apex/ runs `git rebase`" and "the only `git push`" is `core/ci_gate.py`'s. The documents are pushed at `commands/state.py:490` and `commands/docs_branch.py:143`, and rebased at `commands/state.py:484`.
5. **A source that is gone.** `execute/report.py:19` and `execute/review.py:10` explain their branches by `execute.js` at `d348f8d`; no such file is in the tree.
6. **Compatibility.** `routes.py:9`: the line for an old name "is the only compatibility there is". Also there: `GONE` (`routes.py:85`), `OLD_PLAN_DIR` (`state.py:33`), `OLD_BRANCH` (`commands/docs_branch.py:20`).
7. **Factory.** apex 84 took the old drawing out because it "showed a factory that Apex does not have". The code has a factory stage machine (`data/stages.json:15`), a plane (`execute/prepare.py:79`) and a skill (`skills/factory-issue/SKILL.md`).
8. **Activity.** The sidebar phase's `context.md` lists as rejected: "the Activity tab". The panel has it (`orca-ui/src/App.tsx:16`), and apex 18's text lists it as a view.

## 1. The run of a wave

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 245 | One deterministic Python command drives a part, because the workflow tool had no shell and every command needed an agent of its own (ADR 0007) |
| plasma 248, 252 | The first live runs failed: Orca needs a sender terminal, and does not know a new worktree for some seconds (`sender`, `start`) |
| plasma 255 | Workers' questions go to the chat that started the run (`steer`) |
| plasma 256 | A worker is `succeeded` 1 to 2 seconds before its last line exists (`REPLY_GRACE_S`) |
| plasma 315, 328 | A reused process id blocked `--resume`; the branch lock decides who lives (`running`) |
| plasma 371 | A stuck worker was noticed only at its limit, up to 90 minutes later (`STALL_S`) |
| plasma 391 | Parallel tasks end in any order, and a resume that expected plan order failed (`replayed`, `run.py:493`) |
| plasma 397 | A killed run lost its workers' reports with their worktrees (`keep_reports`) |
| plasma 411 | Every worktree is Orca's; the guard stops a run whose shared git setup changed (`vet`, `pause`) |
| plasma 415, 424 | Runs died with the chat's background process, so run and close move into a terminal of their own (`execute/relaunch.py`) |
| plasma 421, apex 22 | A worker's start costs 45 to 64 thousand tokens; the switch of 421 for MCP servers did not work, 22's does (`prepare_worker`) |
| plasma 431 | Of 66 runs 27 failed, about 20 of them by the harness and not the work: retry Orca, pause instead of fail, repair a report in place, CI after each wave |
| apex 15 | 2 of 8 questions never got an answer, one worker waited 198 minutes (`relay`, `qa`) |
| apex 22 | An interrupt pauses a run; an escalation of Orca's is not a question (25 of 28 were a seat out of quota) |
| apex 49 | A close cut while it started a worker threw away two finished reviews (issue 36); Orca takes only a UUID as a repeat id |
| apex 61 | A worker of `apex agent start` asked and stood still for 11 minutes (issue 47) |
| apex 62 | Lines about cut, ended and failed runs said something false |
| apex 63 | A failed start can leave a session open in the worktree the next worker would get (issue 55, "not seen happening") |
| apex 66 | plasma's update asks which runs are open; it must be quick, so git is not started per run (`open_runs`) |

### Repaired twice or more in the same place

| Function | Here | In plasma | What came back each time |
|---|---|---|---|
| `Run.launch` (`run.py:876`) | 15, 22, 49, 62, 63 | 245, 254, 369, 411, 431 | a start with no clear answer: refused (plasma 395), then asked of Orca (49), then a failed one that left something (63) |
| `do_run` (`commands/wave.py:199`) | 21, 25, 27, 62, 66 | 8 | who runs it, and what is printed when the terminal is gone |
| `Run.executor` (`run.py:1346`) | 15, 20, 49, 62, 63 | 245, 431 | which ends of a report spend a round |
| `Run.run_jobs` (`run.py:1230`) | 15, 22, 25, 62 | 245, 255, 411, 431 | best effort, pauses |
| `Run.execute` (`run.py:1721`) | 20, 22, 49 | 8 | |
| `Run.steer` (`run.py:609`), `Run.relay` (`run.py:671`) | 15, 22, 63; 15, 22, 49 | 255, 431 | how an answer travels: a command to the worker (255), a reply to the run (15), Orca's own mail apart (22), a UUID (49), saved together (63) |
| `Run.repair` (`run.py:1301`) | 22, 25, 62 | 431 | what happens when the follow-up gets no answer |
| `answered_no` (`execute/orca.py:104`), 4 lines | 22, 49, 63 | 431 | whether an error means "no" or "not known" |
| `_close_sender` (`commands/agent.py:152`) | 25, 40, 61 | - | when to close the tab `start` made |

An interrupt had three meanings: the process just died, then the run ended `failed` and released its workers (plasma 313), then it pauses (apex 22).

### No longer there

- The workflow script and its stub harness, `apex capacity` with its RAM and quota reading (a fixed cap since plasma 140), the injected base context (plasma 278, ADR 0010).
- A review at the end of each part (plasma 423) and the mail after each wave (plasma 421).
- The announcement for a run cut before the relay existed (apex 22, "nothing can reach it").
- Three run arguments nobody read, `--control-findings`, `worktree_show` (apex 21).
- Reading the tab's screen for a shell prompt, and `agent wait --close` (25, then 40).

Still kept for older states: a run with no `agents` (`run.py:826`), a `wave_ci` record of the old shape (`run.py:1401`), `-council` unit names (`execute/close.py:36`), closes without `args.from` (`execute/cost.py:240`).

### Decisions that bind

- ADR 0007: workers run as Orca workers of a deterministic command. Rejected: a workflow script, the session by hand, a coordinator agent.
- ADR 0006 with its amendment: CI after each wave is behind `project.wave_ci`, off by default (it costs minutes); plasma's own project has it on.
- Heal `v1/03-apex-runs`: a worker found alive after a cut is taken back, not stopped; no path ever starts a worker in a worktree already recorded; the message "the close ends with its process" was not added on purpose.
- Heal `v2/03-waiting-workers`: `wait` only looks at a question and never takes it from the mailbox, or Orca tells the worker its coordinator stopped. Exit 3 means "someone has to look". A failed start goes on by itself where it can; the version that always paused was turned down.
- Issue 58: seven small faults were left, each with its reason in a comment ("would add code to a path nobody has met").
- Research of heal `v1/01`: a scheduler by dependency, parallel fixers, review beside CI and an automatic CI rerun were each measured and dropped (`research/speed-cost.md`, section 3; `research/run-failures.md`, section 2).

### Open issues

31 (one task, one thread in Orca; it notes that the check of who wrote a file works by worktree).

## 2. What a wave leaves is judged

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 245 | `report`, `review` and `findings` port the decisions of the old workflow script |
| plasma 265 | Files the default branch brought in counted as the part's, and a dependency bot's edit stopped a run (`_changed`) |
| plasma 277, 289 | Findings nobody can commit used up all rounds of a green part (`_uncommittable`); a report is read from the recorded worktree, not the path the agent writes |
| plasma 288 | A resumed merge failed on branches it had already merged (`_merged_before`) |
| plasma 327 | A renamed or non-ASCII path hid a protected file (`_diff_names`) |
| plasma 369 | The seats follow the severity of the change; `wave close` builds the record |
| plasma 401 | A closing seat read 22 to 36 of 57 files, and the record owes every file: the brief lists them |
| plasma 423 | Reviewing each part and each fix with every seat spent half a week's quota in a night: one review at the close (ADR 0026), own limit for repairs |
| apex 13 | 7 of 18 CI fixers did not cure their failure and the next one started from nothing: it reads the last one's report (`previous_report`) |
| apex 14 | 15 times good work was refused for its report's form, about 233 minutes lost (`keep_outside`); "no code change cures this" ends without a round; `_scope` checks the size of a change outside the task |
| apex 19 | Every fixer fetched the log again although its brief quoted the end of it; 16 of 16 quoted ends were noise |
| apex 20 | 6 runs stopped on a green gate; repairs were counted per run, so an early slip left a later red gate with no fixer |
| apex 23 | An agent files nothing: what it saw travels in `outside`, with four fields |
| apex 44, 51 | The review record is a public comment: no path of a machine, no text of a finding |
| apex 56 | Commit trailers claimed other people's worktrees after a merge |

### Repaired twice or more in the same place

| Function | Here | In plasma | What came back |
|---|---|---|---|
| `_merge` (`integrate.py:503`), 108 lines | 19, 20, 56 | 10 | what stops a merge and what is only reported |
| `review` (`review.py:145`), 74 lines | 20, 22, 25, 44 | 7 | who is seated after a fix, and which files a re-check reads |
| `record_of_run` (`close.py:127`), 73 lines | 20, 23, 25, 44, 51 | 369, 423, 424 | what the public record may hold: cut (25), paths (44), then no text at all (51) |
| `_write_brief` (`integrate.py:358`) | 13, 19 | 6 | what a fixer is told |
| `_kept` (`integrate.py:708`), 59 lines | 20, 23 | 6 | |
| `judge`, `_read` (`report.py:442`, `254`) | 14, 20, 23; 14, 23 | 245, 277, 347 | which report is good enough |
| `keep_outside` (`report.py:122`) | 14, 23, 49 | - | the shape and the name of an unreadable item |
| `findings` (`review.py:463`) | 20, 21, 22 | 5 | |
| `parcel`, `_critical_floor` (`review.py:108`, `132`), `_severity` (`report.py:356`) | 28, 40, 64, 68; 28, 40, 64, 68; 14, 64, 68 | 369; 423 | each change of `trusted_edits`' arguments (see area 6) |
| `review_facts`, `render_review` (`brief.py:342`, `359`) | 20, 44 | 8; 7 | |

The rule for repair rounds changed three times: rounds shared with the review, then two mechanical ones per run (plasma 423), then two per failure (apex 20). A closing run may use up to 13 fixers in the worst case, by apex 20's own text.

### No longer there

- The stop on an edited check file (`trusted` in the merge result; apex 20) and, before it, the one on a protected path. The change is `critical` instead.
- `_log_tails` (built in plasma 431, deleted in apex 19); the runner section of the executor's instructions (21).
- Issue keys that executors wrote (plasma 296, gone in apex 23).
- The reuse of a part's review at the close (plasma 424).
- The merge decision `decide` with its rules, 520 lines (plasma 350).

### Decisions that bind

- ADR 0026: one review at the close; a fix is re-checked by one fresh reviewer, never the second family. Rejected: a reviewer kept alive, a review per part.
- ADR 0009: the orchestrator writes the report from facts in code (`execute/facts.py`). Rejected: computing the report in Python.
- ADR 0025: arming follows the severity. ADR 0010: a brief carries only paths, there is no shared base context.
- Heal `v1/03-apex-runs`: `wave report` calls a changed `package.json` critical on purpose, to agree with the gate.
- apex 20: no limit per run was added, because 4 "would have cut nothing that 2 per failure does not already cut".
- `tests/test_single_writer.py`: only `integrate.py` merges and reverts.

### Open issues

None.

## 3. The state, the settings and the documents

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 254 | Workspaces whose code is in nested repositories: the home owns the settings, `repo_checkout` is where the code is |
| plasma 275 | A folder lock broke every command on Windows, for a race nobody had seen; it went (no `fcntl` at the top of a module) |
| plasma 279, 309, 310 | One small home for documents; decisions are lines in `context.md`, not a table |
| plasma 341, 385 | A place for work that is not a phase: the heal |
| plasma 386 | One form for a phase, `v1 --phase 8.1`, and milestones such as `v1.102` |
| plasma 398 | Teams: a phase has an author (`team_gate`), documents may be on a branch of their own (ADR 0024) |
| apex 25 | One session's files made the hook refuse another session's commit, and everybody's files stayed staged |
| apex 40 | `docs commit` uses `git commit --only` in place of the lock that 25 had built by hand |
| apex 50 | A team behind a protected default branch could not save its documents |
| apex 53 | Each command found the default branch its own way (`config.default_branch`) |
| apex 57 | One person's project may use the branch too (ADR 0031); a hook's refusal was hidden |
| apex 60, 65 | A heal had a start and no end; it could not be the first thing in a project |
| apex 68 | A `checks` value that is no list was read in different ways |
| apex 71 | `heal new` warned and made the folder anyway, so the next try made it twice |

### Repaired twice or more in the same place

| Function | Here | In plasma | What came back |
|---|---|---|---|
| `_commit` (`commands/state.py:300`) | 25, 40, 57 | (written in 398's command) | how to commit some files beside other sessions |
| `_publish` (`commands/state.py:442`), 59 lines | 25, 50, 57 | 398 | each reason a push is refused gets its own line |
| `cmd_commit_docs` (`commands/state.py:335`) | 25, 57, 71 | 398 | |
| `_pull_default` (`commands/state.py:389`) | 57, 65, 71 | 398 | when "could not pull" must stop a command that makes something |
| `remote`, `disagreement` and their file (`docs_branch.py`) | 50, 57, 65, 71 | 398 | 90 lines, now 139 |
| `new_phase` (`state.py:771`) | 23, 65 | 6 | |
| `load` (`config.py:396`) | 68 | 10 | |

`commands/state.py` went from 495 to 593 lines in apex 25 and back to 553 in 40.

### No longer there

- `decision new`, `decisions.tsv`, `adr.tsv`, the state agent, `state.md` and the check of its length (plasma 279, 310).
- `project state`, the converter from another framework of about 4,700 lines, the status line (plasma 301).
- The tracker's settings and labels in `config.py` (apex 23); `integrations` as a key (53).
- `_while_busy`, the hand-held index lock (25, gone in 40); `docs_branch` needing `team` (`_docs_branch_error`, gone in 57).

`layout.py` was built for plasma's own commit command (plasma 279, 387). Today "No command runs it" (`docs/agent-guide.md:71`); its callers are `tests/test_state_cli.py` and `tests/test_close_record.py`.

### Decisions that bind

- ADR 0008: documents are plain files in the repository. ADR 0031: plasma's and apex's are on the public branch `apex-docs`. ADR 0024, which 0031 widens: the branch is chosen at the start, and no code moves documents between branches.
- ADR 0002: opinions are not settings; a fork is how to change them.
- Heal `v2/01`, answered without a change: `project.factory_branch` stays because a skill reads it; the roles `orchestrator` and `runner` stay in `models`, because without them files that name them stop loading (`config.py:47`).
- Heal `v1/03`: the phase branch starts from the local default branch, asked and kept.
- Heal `v2/01`: moving a phase's documents into its branch was not built.
- `AGENTS.md` rule 3: an old name is refused with one line, never kept as an alias.

### Open issues

72, point 2 (a repository nobody has pushed yet: the line named does not say what to do).

## 4. The checkouts and the machine

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 123 | A fresh worktree has no installed dependencies, so every check failed. A link to the main checkout and a copy were both turned down (`worktree_setup.py`, module text) |
| plasma 222, 223, 224, 232 | The base checks took 15 to 35 minutes and ran again for a commit already proven |
| plasma 234 | Two gates at once took twice as long and gave false failures (`gate_lock`) |
| plasma 266, 315, 328 | One session's cleanup could take a live run's worktrees (`_refuse_live`) |
| plasma 313, 326 | A stopped run left its checks and installs running |
| plasma 364 | Windows and macOS: process groups, locks, private files (`sysutil.py`) |
| plasma 411 | One place makes and removes a worktree (`spawn.py`); the guard on shared git setup |
| plasma 418 | A project with CI never falls back to the full local checks |
| plasma 424, 426 | False stops of the guard: another branch's tracking lines, and file modes on Windows |
| apex 9 | The ignored-file check stopped runs that launch no task |
| apex 37 | `pid_alive` answered yes for a process that ended while it was asked |
| apex 56 | Only what a run's own files record is removed (issue 52) |

### Repaired twice or more in the same place

| Function | Here | In plasma | What came back |
|---|---|---|---|
| `prepare`, `_prepare` (`prepare.py:453`, `468`), 13 and 136 lines | `_prepare`: 9, 19, 21, 23 | 11; 6 | order of the refusals |
| `_base_is_green` (`prepare.py:400`) | - | 222, 223, 232, 245, 279 | what stands in for running the checks |
| `cleanup` (`cleanup.py:315`) | 56 | 245, 266, 397, 411 | what belongs to a run |
| `_refuse_live` (`cleanup.py:258`) | - | 266, 275, 315, 328 | who is alive: the pid, then the branch lock |
| `run_check` (`core/verify.py:129`) | - | 222, 223, 235, 313 | time limits and leftovers |

Ownership of a worktree had two rules: the `Apex-Run` trailer of its commits, since before the import, then the run's own records (apex 56).

### No longer there

- `of_run` and `_owned`, ownership by trailer (apex 56).
- The local full suite as a stand-in for CI (plasma 418).
- The check for added file names (built and deleted in plasma, 237).
- The folder lock of plasma 266 (gone in 275).

### Decisions that bind

- ADR 0005 against the port: see "Where a text and the code disagree", 1.
- `execute/cleanup.py` never forces a removal, and lists leftover processes without killing them (module text).
- Heal `v1/03`, Watch: never run `apex wave remove` with an apex older than apex 56.
- Research of heal `v1/01`: the guard's rule for a default branch moved back to pushed history was left alone, one stop in 82 runs.
- `tests/test_state.py` holds that `state` imports without `fcntl`.

### Open issues

31 (its proposal would let readers share a writer's worktree).

## 5. The plan, the sidebar's data and the walk

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| apex 2, 4 | The plan block and the discuss: form is checked by a script, judgement by two critics |
| plasma 139 | One table of commands (`routes.py`), after the commands had grown without a grammar |
| plasma 218, 332 | Plans passed the lint and were refused later by `wave new` |
| plasma 237 | Word limits and headings nobody reads left the lint ("passive guards") |
| plasma 292, 297 | Text in double quotes was run by the shell: `-file` twins (`textopts.py`) |
| plasma 304 | `plan status` with no step says where the chain is |
| plasma 431 | A task of 57 files filled its worker's context: warn at 12 files, refuse above 25 |
| apex 8, 25 | False words of the lint about a chain past its stages, and a part's folder read alone |
| apex 18 | One JSON for the sidebar in 0.98 s; `wave list` took 4 to 6.5 s, past the panel's time limit (`_states`) |
| apex 41 | On Windows a program in the current folder was found first |
| apex 71 | The severity shown at the stop was lower than the gate's, and a person decides on it |

**The walk was built twice.** plasma 103 (with 125, 126, 198, 211, 216 as repairs) made it; no live run found its planted fault, and plasma 351 deleted it, about 8,900 lines with its tests. It came back on 12-08, in 621 lines on a browser driver, and plasma 407 and apex 53 repaired it since. A real walk in December took 13 minutes and found five defects that two reviews had missed (issue 29).

### Repaired twice or more in the same place

Here, no function of this area was changed by three pull requests. In plasma: `check` (`plan_form.py:363`, 6 times), `chain` (`plan_step.py:401`, 3 and apex 8), `_size`. `routes.py` changes with each command by design.

### No longer there

- The first walk: planted control, verdict page, Firefox path, screenshots (plasma 351).
- The tree checker, the playbook commands, `keys.py` (plasma 229), the budget (237), the citing of decisions by number (309).
- `fwx test` and its redirect (25); `part` above `size.parts` as an error of a part's own folder (25).

### Decisions that bind

- ADR 0027: `apex pr status` and `apex pr wait` are one noun with one reader; `wave list` stays local; there is no `apex status`.
- ADR 0022: apex's questions ask for no recommendation. (`skills/catch-up/SKILL.md:63` says "the recommendation first", for its own next step.)
- Plasma's `v2/02-simplify-commands` holds a rule for when a command earns its place: a gate an agent's report cannot prove, an outside process with a life of its own, bulk generation, or what the owner types. Its status says "not started".
- The sidebar gets its data from one command made for it, not from several (`v1/phases/01-orca-sidebar/context.md`, Assumptions).

### Open issues

72, point 1 (`_parcel_line`, `plan_step.py:374`, in a workspace of several repositories). 29 (whether the walk compares with the screen before).

## 6. The checks and the gate

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 245 | GitHub CI decides the end of a part, because local load gave false failures (ADR 0006) |
| plasma 365, 366, 410 | Who reviews and who merges follows from the paths of a change; the gate runs from the base, so a change never judges itself |
| apex 11 | A red optional check looked like a stop: required checks are read from GitHub |
| apex 13 | `verify --pr` ran the checks by hand and posted red on a green change; it reads CI now |
| apex 21 | Arming stopped at "unstable status" though every required check had passed |
| apex 24 | The gate had no test since it moved |
| apex 26 | Every file the gate loads is critical |
| apex 27 | On a stacked change GitHub lists other files than git; the record is not posted then |
| apex 28 | The scripts around a check's script count too, so `package.json` was read by its patch |
| apex 40 | That reader went: any changed `package.json` is critical, a version bump too |
| apex 42 | A dependency bot can be the author in a record, when GitHub proves it (issue 34) |
| apex 43 | The secrets scans are plasma's two steps, word for word |
| apex 51 | apex's own critical paths hold in every repository |
| apex 54 | Each push to the default branch has a CI run of its own |
| apex 64 | A lock file counts whatever the checks are, so the setup is no longer asked for |
| apex 68 | A recipe whose `checks` is no list is an error |

### Repaired twice or more in the same place

| Function | Here | In plasma | What came back |
|---|---|---|---|
| `trusted_edits` (`core/trusted.py:130`) | 26, 28, 40, 51, 64 | 123, 361 | how exactly a package file is read: 26 and 28 refined it, 40 stopped reading, 64 dropped the last condition |
| its callers: `_parcel` (`commands/tags.py:167`, `core/arm.py:48`), `parcel` and `_critical_floor` (`review.py`), `_severity` (`report.py`), `evaluate_head` (`gate/review_gate.py:92`) | 28, 40, 64, 68 each, or most of them | 365, 369 | five places ask the same question, so each change of its arguments changed all |
| `_record` (`commands/tags.py:216`) | 27, 42, 44 | 365 | reasons not to post |
| `recipe` (`gate/review_gate.py:49`) | 28, 64, 68 | - | |
| `verify` (`core/verify.py:255`) | 13, 19 | 8 | |
| `base_green`, `_verdict` (`core/ci_gate.py:105`, `214`) | 19, 53; 13, 19 | 5; 3 | |

apex 40 checked the simpler rules against the old: all 264 cases the old handed to the owner stay, and 61 more join.

### No longer there

- The `package.json` patch reader (26, 28; gone in 40), `used_scripts`, `_setup_reasons` and the setup argument (64).
- `decide` (plasma 350) and `lint_models.py` (21).
- The tracker's half of the labels (23). A required approval of the outside review bot (plasma 366, ADR 0021).

### Decisions that bind

- `.github/tags.json`: critical are `gate/`, `.github/`, `core/tags`, `core/record`, `core/globs`, `core/trusted`, `data/tags.default.json`, `plasma-plugin.json`. The rest of `core/` and `execute/`, `config.py`, `state.py`, `plan.py` and `plan_form.py` are high; `commands/` matches no tag and is medium.
- ADR 0025 (arming), 0026 (what a record accepts), 0032 (who may merge a critical change), 0016 (agents merge up to high).
- apex 40, kept on purpose: the globs for `.so`, `.pyc`, package folders and `.gitattributes`.
- apex 64: a lock file alone waits for the owner, a bot's update included.
- apex 21, kept: `evaluate` in `gate/`, "not worth touching for three lines".
- Heal `v1/02`: apex calls no plasma command for its own checks, since it runs without plasma.
- A guarded repository gets a change of the gate only when its pinned commit moves.

### Open issues

None.

## 7. The texts that steer agents

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 200, 230 | Steer up front in the brief, instead of guards after the fact |
| plasma 278 | Injected context cost every start and most agents did not use it (ADR 0010) |
| plasma 299, 303 | One long session skill became premortem and execute, with one reference file per stage |
| plasma 385 | Wayfinder sizes work in one place; three places had sized it before |
| plasma 403 | The owner's commands start when asked for in words |
| apex 10 | An orchestrator fixes only what its phase or heal is for |
| apex 17 | catch-up is the triage; the old one is `recap` |
| apex 19 | A fixer's brief contradicted itself and two fixers stopped to ask: a standing rule is said once, in `agents/executor.md` |
| apex 23 | One rule for filing issues, and only the session files |
| apex 45 | `factory-issue` could file the same issue twice |
| apex 59 | Nothing made the four documents that `discuss` starts from (issue 30) |
| apex 71 | Skills said wrong things about a theme and about parts |

### Repaired twice or more in the same place

- `agents/executor.md`: 13 plasma and apex 15, 19, 20, 21, 23, 25, 56. Two rules in it were wrong when written: that a CI fixer may not edit the failing test (19), and that `TMPDIR` is exported, which does not last between calls (25).
- `skills/execute/references/executing.md`: 9 plasma and apex 15, 20, 22, 23, 51. `closing.md`: 10 plasma and 23, 51, 53.
- `docs/agent-guide.md`: 27 of the pull requests here; it holds a section for every command, and `tests/test_agent_guide.py` fails without it.
- `skills/discuss/SKILL.md`: 20 in all, 18 of them in plasma.

### No longer there

- The session skill, the state agent, `playbooks/execute.md`; `playbooks/style.md` and `docs/session-rubric.md` (21).
- `ui-review.md` (plasma 351).
- Tests that pin sentences: most in plasma 237 and 372, two more in apex 45 ("a better wording turned them red, and a wrong rule with the same words passed").

### Decisions that bind

- ADR 0022 (no recommendation asked for), 0010 (paths, not context), 0029 (only the leading session files issues; rejected: a command over `gh issue`).
- ADR 0018: `docs/` holds only what code reads or cites.
- Heal `v2/02`: only the typed command starts `setup-documents`; it uses one model and starts no agent; the research agents, the writer and the two reviewers of its first version were left out.
- `AGENTS.md` rule 6 and `NOTICE`: `copied-from:` only over text taken word for word.
- Measured in apex 2: a shorter critic text explored more and cost more, so the post-mortem kept its longer one.

### Open issues

72, point 3 (`skills/execute/SKILL.md` and `skills/setup-documents/SKILL.md` leave out the production branch). 33 (lead a phase from another harness).

## 8. The sidebar and the web page

### What built it, and the reason that still shapes it

| Pull request | Reason |
|---|---|
| plasma 151, 152, 172 | A chip and a plain panel in Orca |
| apex 18 | The sidebar. `orca-ui/` is apart because Orca counts `node_modules` in a plugin folder and refuses 2,000 entries; the bundle is committed because Orca does not build it; programs start by their full path |
| apex 73 | The website moved in, with its design taken from plasma's as a package at one commit; no code of apex reads it |
| apex 74 | The landing page, drawings in WebGL |
| apex 76, 78 | The layout for phones |
| apex 80 | Visitors saw black before a drawing was ready: a still is built for each |
| apex 82 | Dead styles and shader code out; the built CSS stays the same |
| apex 84 | The tree in the README is drawn from the docs' own source, and a check fails when they differ |
| apex 85 | The plates of the first screen, redrawn; the bolder version was turned down |

### Repaired twice or more in the same place

`orca/src/` and `orca-ui/src/` were changed by apex 18 alone since the sidebar exists, so nothing was repaired after its merge. The landing page's styles changed in 74, 76, 78, 79, 80, 81, 82, 85, most of them a new look and not a repair.

### No longer there

- A new look and two bundled fonts, taken out of 18 before its merge by the owner's decision.
- The old workflow drawing, 20,499 lines of source (84).
- The first commits of 85.

### Decisions that bind

- `v1/phases/01-orca-sidebar/context.md`: React is bundled, on purpose; the patterns of another project lead; the panel follows the workspace in view; Merge is in the panel; a whole view is proposed for removal, "never removed silently".
- The plan of this heal: the look does not change.
- apex 82 keeps `--raise-2`, which looks unused here, because the design package reads it.

### Open issues

32 (what comes after the first sidebar). 72, point 4 (`apps/webpage/tools/publish.sh`).

## Flow: how a fault became code

1. A real run failed or stopped. Its state, step files and transcripts were kept (`<git dir>/apex/runs/`).
2. A study counted the causes: 66 runs (plasma 431), 73 (apex 13 to 15), 82 (heal `v1/01`), 90 (apex 19).
3. A pull request repaired each cause, with a test seen failing first.
4. The review of that pull request found narrower cases of the same path. They became issues (35, 55, 58) or the next pull request: 15 to 22 to 49 to 63 for questions and starts.
5. From 12-22 on some pull requests mostly deleted: 21 (-926 lines), 23 (-3,281), 40 (-992).

## Limits

This file covers why and when. What each module does, and who calls it, is `context-map.md` beside it. The tests are named only where they hold a decision.

## Files read

- Pull requests of this repository: the text of 2, 4, 5, 9, 11, 13 to 15, 18 to 28, 37, 38, 40 to 45, 49 to 51, 53, 54, 56, 57, 59 to 66, 68, 71, 73, 74, 80, 82 to 85 (long ones cut at 4,000 to 6,000 characters). The rest by title and changed files.
- Pull requests of plasma's repository: the opening of about 65 of them between 103 and 432. The rest by title only, 200, 211, 216, 218, 223, 230, 278, 299, 303 and 403 among them, so their reasons above are their titles'.
- Issues 24, 29 to 36, 39, 46 to 48, 52, 55, 58, 67, 69, 70, 72.
- Every closed heal's `plan.md` and `status.md` here, the research of `v1/01`, the sidebar's `context.md`; plasma's ADRs, its heals `v2/02`, `03`, `05`, `06`, `07`, and the contexts of `v2/02` and `v2/20`.
- Code in full: `execute/run.py`. In part: `orca.py`, `cleanup.py`, `close.py`, `guard.py`, `prepare.py`, `relaunch.py`, `spawn.py`, `commands/state.py`, `docs_branch.py`, `routes.py`, `tests/test_single_writer.py`. All other modules of areas 2 to 6: module text and list of functions.

## Unproven

- "Changed by" counts a pull request when its merge diff touches a line of the function. A function that was moved or renamed starts at zero, so old counts are floors. Commits put straight on plasma's default branch, without a pull request, are not counted.
- What came back at each repair is read from the pull requests' texts, not from each diff.
- The run records are one machine's. Runs of other people or of removed state folders are not in them.
- Which pull request brought the second walk back was not found: its commits are of 12-08 and reached the default branch without one that the history names.
- The number of lines that repair code takes in each file was not measured.
- Whether the old session's texts (area 7) were each replaced one to one was not traced.
