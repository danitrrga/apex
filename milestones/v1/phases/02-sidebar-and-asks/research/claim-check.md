# After round 6: the last three lines, checked by the orchestrator

H1, H2 and H3 of round 6 are corrected in `context.md`. The new line about runs was tried with a script over every `state.json` of both repositories (182 runs): 163 say their phase or heal by `part_dir`, 19 by the branch, none by neither. 160 say it by both, and the two never disagree. H2 and H3 only took a claim away.

---

# Claim check, round 6: finding runs, `met`, and the menu again

Read on 2026-12-31: the changed lines of `context.md` and `panel-shape.md`, and the diff of `demo/settled/sidebar.html` (its code; not opened in a window). Marks: **[ran]**, **[read]**, **[inferred]**.

Counts: 1 false, 1 contradicted, 1 unproven, 13 true.

| Finding of round 5 | Now |
|---|---|
| G1 name on pointing | Answered: a handler for pointer and keyboard focus writes the name in the line below [read] |
| G2 who fills `met` | Answered |
| G3 unknown goals drawn as not met | Answered: the sample holds `null`, and only the number shows |
| G4 runs in another repository | Answered: see H1 for the path |
| G5 runs under the old folder name | Answered: the lines say which are read and which are not |
| G6 first sentence | Answered |

| # | Claim | Evidence | Changes the plan |
|---|---|---|---|
| H1 false | "A run names the full path of its part, and that path says which project and phase it belongs to" (`context.md`; `panel-shape.md` "`part_dir` tells which are this phase's") | [ran] 19 of the 176 runs in Plasma name a part in a temporary folder or under `.git/apex/heal-07/parts/`, with no `.apex` in the path. All are on `apex/v2-heal-07-*` branches: parts 09, 10, 11, 14, 15 and 31 of the clean-up | **Yes, a little**: the reader must also match a run by its branch name, or the clean-up the owner is to look at loses these agents |
| H2 contradicted | The yellow or red block is "the one exception" to the small mark | [read] The dial's tick of a waiting phase is painted too (`.dial .wait u`), and the milestone list's bar (`.ms .t5 u.wait`) | No |
| H3 unproven | "The true times are in 'What happened'" | [read] The page draws each agent from start to end. The reader's `started` has no field on disk (`state.json` moves it on a question or restart) and `ended` is the report's time where one was kept. Claude agents have their transcripts; others only these | No: success 3 lets these stay empty |

True:
- Orca's `project.list` gives the path of every repository, and the worker may ask it with the capability it has [read]. Orca knows the Apex repository nested in Plasma; runs lie in Plasma's (176), Apex's (6) and one other project's [ran].
- 07.1's run lies in Apex's repository [ran].
- Runs from before the rename in the project's own repository (84 in Plasma's) can be read, those in another are left out [ran].
- `met` can be read where the text says: a closing run of a phase names the phase's folder, and its `*-findings.json` hold `criteria` with `met` [ran, round 5]. A phase closed part by part has none.
- Planned waves come from each subphase's `plan.md`, since the phase's holds one task a subphase; `args.waves` and the workers are in `state.json`; another machine has the plan only.
- The block of a waiting agent is yellow, of a failed one red; Apex starts only a few agents at once.
- The menu's ends say how many more and carry the mark of a hidden step that waits or failed [read].
- A goal shows up to the first full stop, colon or ", and"; until judged only the number shows [read].

For the plan [inferred], not counted: `alive` must now be asked with `apex wave list` in each repository that holds runs (three here), where `council-approach.md` speaks of one program; `met` is `yes`, `no` or `unproven` on disk and the page has two marks.

---

# Claim check, round 5: the menu, the goals and "Idle"

Read on 2026-12-31: the changed lines of `context.md`, `waits-for-you.md`, `panel-shape.md`, and the new `demo/settled/sidebar.html` (its code; not opened in a window, and no earlier copy to compare). Marks: **[ran]**, **[read]**, **[inferred]**.

Counts: 1 false, 5 contradicted, 0 unproven, 11 true. **R8 answered** (the guide is named). **R9 answered** (a chat that takes over leads from its first `apex stage` or run; line 5 of `panel-shape.md` says it with garbled grammar).

## False and contradicted

| # | Claim | Evidence |
|---|---|---|
| G1 false | "Pointing at a step reads its name in the line below" (`context.md`) | [read] The line below shows the name of the **open** subphase (`in13`, `.nm1`). The steps of `menuD` carry `data-nm` and `data-sy`, which nothing reads; they have no `data-tip`, and no CSS uses `attr()` |
| G2 contradicted | A review fills the goals' `met` (`panel-shape.md`) | [ran] v2/24 was closed part by part: its close run stands on `24.1-update-command`, and its `C1`..`C5` are the part's criteria, not the phase's `C1`..`C5` (other texts). No run judged the phase's goals. [read] The factory phase closes by part, and `F:plan.md` says its five criteria are never asked of a reviewer: the first real phase to be watched gets no `met`. [inferred] Only a close run whose `part_dir` is the phase folder may fill them, or a part's `C1` shows as the phase's |
| G3 contradicted | Goals that are not known are left out, never a number (success 3, rule 2 of the shape) | [read] The page knows only `done` and `todo` (`goals13`): `met: null` draws as "0/5 met" with open circles, before a review and for good after a close by parts |
| G4 contradicted | The agents of every subphase are on disk where the phase is read | [ran] The run of 07.1 is alive now, in the **Apex** repository's git folder; its documents are in Plasma's. `apex wave list --phase` of v2/07 from Plasma lists 0 runs, from Apex it lists it. A run is kept in the repository where it was built. The reader must read each repository a part was built in, and nothing in the shape or in `context.md` names them: Plasma's `project.repos` holds only `cache-tax` |
| G5 contradicted | After its run a subphase's agents are found | [ran] 84 of 176 runs name their part under the former folder name `.fwx/`, and `state.plan_path` matches `.apex` only. v2/20 has subphases and runs, and `apex wave list --phase` gives none |
| G6 contradicted | The goals show "the first sentence of each" | [read] `cut13` cuts at the first `. `, `: ` or `, and ` |

## True

1. 21 states at 340, 280 and 520 px, two in light [ran].
2. "Idle" and the goals are drawn; the owner's "2. good, 3, yes" is in `audit.tsv`.
3. A step has its number, done of all or a tick, a column for each wave and a block for each agent (`menuD`, `in14`).
4. With more steps than fit, the row shows a window with "k more" at its ends.
5. A click opens the goals, a second click the whole text of one.
6. The phase's goals are the `criteria` of its own `plan.md`, with and without subphases (v2/07, 20, 21, 23, 24, 25) [ran]. Each subphase's plan has criteria of its own.
7. Before a run, the planned waves of every subphase are on disk: each subphase folder has a `plan.md` with tasks and waves, the outlines 07.6 to 07.10 included [ran].
8. During a run, `state.json` holds `args.waves` and the workers (07.1, wave 4) [ran].
9. A close run on the phase folder judges the phase's criteria under plain ids and the parts' as `NN.M/C1` (`integrate.py:325-346`, `close.py:275`). `met` is `yes`, `no` or `unproven` in `runs/<R>/<n>-findings.json` and `-summary.json`, on that machine only: the committed `close-record.json` has no criteria [ran].
10. R8's line names the three texts and four test files.
11. R9's line holds against `skills/execute/SKILL.md:44`.

## For the plan [inferred], not counted

- Waves come from each subphase's `plan.md`. The phase's `plan.md` holds one task for each subphase, with wave numbers of the whole phase: read for the menu it gives one block a step.
- Fixers and resolvers carry no wave (113 such workers beside 146 task workers in the runs that are not closes), so they can only be `fix` steps of their own.
- After a run everything is on this machine only: elsewhere the plan gives the planned waves and no states.

---

# Claim check, round 4: the lines changed since the third report

Read on 2026-12-31: the diff of `context.md`, `waits-for-you.md` and `panel-shape.md`. `council-approach.md`, `heal-pull-requests.md` and the factory documents did not change.

Counts of the changed claims: 0 false, 2 contradicted, 1 unproven, 7 true.

| Finding of round 3 | Now |
|---|---|
| R1 factory documents | Answered: the sentence about the documents is true. The agreement is now put on a mail (R10) |
| R2 subject forms and tests | Answered for `closing.md` and the four test files; a third text shows a form (R8, missed by round 3) |
| R3 when the pin can move | Answered |
| R4 cut run | Answered |
| R5 `paused` | Answered |
| R6 "a few seconds" | Answered: no timing is claimed now |
| R7 Orca's row and its title | Answered: now looked at first, so not a claim. **It can turn the title pull request over**: if the row shows no subject, that pull request changes nothing the owner sees, and their decision "a title a person can read" needs their word again |

| # | Claim | Evidence |
|---|---|---|
| R8 contradicted (`context.md`) | The title pull request changes the forms that `executing.md` and `closing.md` show | [read] `A:docs/agent-guide.md:708` shows `[<phase>] close <done\|failed\|needs-owner>` too |
| R9 contradicted (`waits-for-you.md`, and line 5 of `panel-shape.md`) | The note of `apex stage` leads "when a new chat takes the phase over" | [read] `A:skills/execute/SKILL.md:44`: a chat that resumes a phase skips the stage sentence, since the last row is already written. It writes no note until the stage next changes, or names itself only by starting or resuming a run. [inferred] A takeover at a part's review keeps showing the old chat |
| R10 unproven (`context.md`) | The factory phase's chat agreed to the shared files by mail | No document holds it; the mail was not read |

True: `plasma update` refuses while a run is open in any project, a cut one included (`run.py:267-288`, `plugins.py:796-800`, `update.py:618-635`); the factory documents say the reader is this phase's now and a run takes master in first; four test files compare the mail subjects [ran]; a cut run is `active` with its process gone (`run.py:1777-1795`); a question shows early until it reaches the chat; in a first discuss no `apex stage` has run, so no chat is known; nothing on disk says today that a run waits for Orca (`orca.py` retries and writes no state).

[inferred], not counted: "the newer of these two" compares a run's naming with a note of `apex stage`, and `state.json` keeps no time for a chat that a resume names later.

---

# Claim check, round 3: what changed since the second report

Read on 2026-12-31: the changed lines of `context.md` and of `research/{waits-for-you,panel-shape,council-approach,heal-pull-requests}.md`, and the factory phase's new commit. Marks as below: **[ran]**, **[read]**, **[inferred]**. Lines that name a thing to try first, or a choice of the plan, are not counted as claims.

Counts of the changed claims: 1 false, 4 contradicted, 2 unproven, 19 true.

## False and contradicted

| # | Where | Claim | Evidence |
|---|---|---|---|
| R1 false | `context.md` | "The factory phase has these points in its own documents since 2026-12-31" | [read] Its documents hold that the sidebar's phase writes the reader now (`F:context.md:119`, 07.3, 07.7) and that a run takes `origin/master` in (`F:plan.md:140`). [ran] A search of `F:context.md`, `plan.md` and every part plan for "merges second" and "keeps both" matched nothing, and no line says this phase also changes the two skill texts, `run.py`, `close.py`, `checks.yml` or the guide |
| R2 contradicted | `context.md` | The mail-title pull request changes the subjects, "the form that `executing.md` shows, and the test that compares them" | [read] `A:skills/execute/references/closing.md:31` shows `[<phase>] close <status>` too. [ran] Four test files compare subjects: `test_close_loop.py:341` and `test_wave_run_steer.py:580` whole, `test_wave_run_ci.py:451` and `test_wave_run_resume.py:660` in part |
| R3 contradicted | `context.md` | The pin of Apex moves only when no run is open, since "Plasma refuses" | True for `plasma update` and `plugin update`. [read] `plasma plugin add OWNER/REPO@SHA` writes the pin and asks nothing (`P:plasma/plugins.py` `_add`; `update.py:612`, "asks its running version nothing") |
| R4 contradicted | `waits-for-you.md` rule 1 | A run that stopped is on disk as `failed` or `needs-owner` | [read] A cut run (interrupt, closed terminal, Orca not answering) tells the chat `needs-owner` but its state stays `active` (`A:lib/apex/execute/run.py:1777-1795`). Rule 1 does not catch it, so an idle chat over a cut run shows no "Waits for you" |
| R5 contradicted | `panel-shape.md` `lead.state` | `paused` is a run whose process is gone, which the chat resumes | [read] The approved `sidebar.html` draws paused as "waits for Orca" and "It goes on by itself". A dead run does not go on until somebody resumes it |

## Unproven

| # | Claim | What was looked at |
|---|---|---|
| R6 | A question reaches the leading chat in "a few seconds" (`waits-for-you.md` rule 3) | It depends on the run's mail waking the chat. `orca orchestration send --help` says "Status never wakes"; `executing.md:8` says it wakes. Not tried. If it does not wake, the line stays, which is still right |
| R7 | Orca's row of the mail stays and shows a readable title (unchanged lines of `context.md`) | Not seen on screen (old U8) |

## True

| Changed claim | Evidence |
|---|---|
| "Stopped" is drawn for the orchestrator's line | [read] `sidebar.html` |
| All 71 runs of heals name their chat | [ran] |
| A run names its chat in `flags.orchestrator` | [ran] 169 of 176; 7 name none |
| Only the leading chat runs `apex stage` on an open phase | [read] the skills; the other writers close or cancel. A failing run writes its row without the command |
| `cost.py` and `cancel_phase` read the sessions folder | [read] `cost.py:266`, `state.py:877-901` |
| `orca agent read` gives the last turn's state and no time | [ran] round 2 |
| The three Orca calls take about 0.3, 0.5 and 0.4 s | [ran] round 2 |
| `blocked` and `waiting` mean a person is needed | [ran] `orca agent list --help` |
| The time of an answered question is not kept in `state.json` | `run.py:1067, 1091, 1099`. [inferred] the files under `told/` still carry it |
| Of five older phases without a run, one has a branch with the phase's name | [ran] round 2 |
| 13 of the 15 closed heals have proved pull requests; v2/02 and v2/04 have none; v2/08 is open | [ran] no `Closed:` line in v2/08 |
| 130 pull requests in 14 of 16 heals | [ran] round 2 |
| The factory phase now says the reader is written by this phase and subphase 7 only moves it | [read] `F:context.md:119`, 07.3, 07.7 |
| `apex wave run` takes `origin/master` into the branch before its first wave | [read] `run.py:1707-1708`, `integrate.py:456-490` |
| The pull request that brings 07.1, 07.3 and 07.4 to master comes before the removal of `panel.py` | [read] merge table of `F:plan.md` |
| The `files` lists of 07.1 to 07.5 name none of `cost.py`, `plan.py`, `commands/stage.py` | [ran] on the new plan files |
| The factory phase changes the two skill texts (07.4), `run.py` (07.1, 07.5), `close.py` (07.1 only), `checks.yml`, the guide | [read] the `files` lists |
| Apex's settings name no other repository, so a wave cannot build the design and Plasma parts | [ran] `project.repos` is empty; [inferred] the second half |
| Orca's types are not in git, and the page holds none of them | [read] `orca/.gitignore`, `orca-ui/tsconfig.json`, `bridge.ts` |

## The findings of the second report

| Finding | Now |
|---|---|
| F1 no turn time in `agent read` | Answered |
| F2 who makes or binds a phase | Answered: only `apex stage` writes the note |
| F3 time of an answered question | Answered |
| F4 older phases without pull requests | Answered |
| C1 heal tied to no chat | Answered |
| C2 `blocked`, `waiting` | Answered |
| C3 closed heals | Answered |
| C4 programs started | Answered |
| C5 factory on the reader | Answered |
| U1 master before each part | Answered, and true in the code |
| U2 agreement with the factory | Answered wrongly (R1) |
| U3 `done` with work in the background | Answered by the author's looks with subagents. Not reproduced: this check's parent chat was mid-turn, `working` in both |
| U4 `updatedAt` | Answered by the same looks |
| U5 a chat gone after a restart | Now "to try first", not counted |
| U6 `ORCA_AGENT_SESSION_ID` | Answered: without it nothing is noted |
| U7 the commands from the worker | Now "to try first", not counted |
| U8 Orca's row and its title | Still open (R7) |
| U9 type check without Orca | Answered. [inferred] `typescript` must still be added, and any `package.json` change is critical |
| U10 `lead.model`, `paused` | Answered for the source; `paused` see R5 |
| U11 one second | Answered for the calls (side by side). 200 agents is a measure of the reader, not yet taken |

## Trying first: what could turn the plan over

- **The three commands from the plugin's worker: yes.** `lead`, rules 1 to 3 and "Idle" rest on them. The host's own `agents.list` answers per workspace and is not known to list native chats. [inferred] The risk looks small, since the worker already starts Orca's CLI for `plugin open`.
- **The list after a restart of Orca: no.** It changes one label.

## Seen beside the claims, not counted [inferred]

- "Idle" is nowhere in the approved `sidebar.html` (0 hits), and the sample holds no `idle` lead.
- With a run, the run's chat leads for good: a new chat that takes the phase over writes `stage` rows that the reader does not prefer.
- Before the first `apex stage`, so during a first discuss, no chat is noted and nothing shows.
- "Between two runs of the factory phase" is not enough for the pin: a cut run also counts as open, and every project on the machine is asked (`run.py:274-286`, `plugins.py:796-800`).
- Keeping `panel.py` after the new page departs from `A:AGENTS.md` rule 2. No issue for its removal is open yet.

---

# Claim check, round 2: the context frozen again after the corrections

Read on 2026-12-31. Apex master at `37f874bf`, Orca 1.4.316. `A:` Apex repository, `P:` Plasma repository, `D:` design plugin, `F:` `P:.apex/milestones/v2/phases/07-factory`. The factory phase was executing 07.1 during the read, on branch `apex/v2-07-factory`.

Marks: **[ran]** a command or script of this check, **[read]** the code or a document, **[inferred]** a conclusion drawn from the two.

Counts: 4 false, 5 contradicted, 11 unproven, 17 true.

## 1. False

| # | Claim | Evidence |
|---|---|---|
| F1 | `orca agent read` shows that the chat ended its turn **after** a question came (`waits-for-you.md` point 2; `context.md` "that chat has ended its turn"; `panel-shape.md` last line) | [ran] The output has no time: entries hold `kind, role, text, name, state`, the top holds the state of the latest turn. `state_started_at` or the like appears nowhere. [inferred] "`done` while the question is open" is only a stand-in: it is also true in the moment before the run's mail wakes the chat |
| F2 | "Only the leading chat runs these" (`apex stage`, making a phase, `session attach`) | [read] `A:skills/wayfinder/SKILL.md:46-49`: a chat makes several phases, and a heal chat makes phases it does not lead. `A:lib/apex/commands/state.py:112-113`: `apex session` alone binds a chat to the only open phase. [inferred] A wayfinder chat noted on several never-started phases would show "Waits for you" on each once it is idle |
| F3 | Until the new loop, a run's questions are shown "from their own times" (`panel-shape.md`, What happened) | [read] `ask_since` is set to `None` once answered (`A:lib/apex/execute/run.py:1067, 1091, 1099`). [ran] 3 of 755 workers still hold it; a `relay` entry has no time (`answer, dispatch, extra, giving, question, refused, subject, text, unit`). Start of the run and the report files do have times. [inferred] `runs/<R>/told/<n>.md` mtime is a possible source |
| F4 | An older phase with no run here still shows its pull requests, by the branch name (`council-approach.md` "names, dates and pull requests"; `panel-shape.md` `items{}`; success 2) | [ran] No merged Plasma pull request has an `apex/` or `fwx/` branch for v2/04, v2/06, v2/21 or v2/22. Of the 5 no-run phases only Apex v1/01 has one. Reading both prefixes does not help |

## 2. Contradicted

| # | Claim | Evidence |
|---|---|---|
| C1 | "A heal is tied to no chat, so it never shows this" | True for the commands: `apex heal new` binds nothing (`A:lib/apex/state.py:843-845`). [ran] But all 71 runs on heal branches name their chat in `flags.orchestrator`. The clean-up with 33 pieces is such a heal. `premortem.md` round 2 says the same |
| C2 | "`done` covers ... a talk that waits for an answer", and the rule "idle = Orca lists it as `done`" | [ran] `orca agent list --help`: `blocked` and `waiting` "both mean the agent needs a person". A chat at a permission or a question prompt is not `done`, and no rule of `waits-for-you.md` shows it |
| C3 | The merged pull requests of the **closed** heals: 14 of 16 | [ran] `v2/08-sensitive-files` has no `Closed:` line (`state.heal_open` reads it as open), yet the table lists 3 pull requests for it. Closed heals with pull requests: 13 |
| C4 | No program every few seconds except `apex wave list` and `orca agent list` (`council-approach.md`) | [read] `waits-for-you.md` point 2 adds `orca agent read` while a question is open; `panel-shape.md` takes `commits` from git. The same file's part 1 still puts the title in the reader's part, `context.md` in a pull request of its own |
| C5 | The factory phase agrees that the reader is built now | [read] `F:context.md:49` says "builds the reader of its data now". `F:context.md:119`, `F:07.3-daemon-and-build-loop/plan.md:111` and `F:07.7-the-rest-of-the-code/plan.md:86` still say "after the merge that follows 07.4" |

## 3. Unproven

| # | Claim | What was looked at |
|---|---|---|
| U1 | The factory's branch "takes master in before each part" | [ran] A search for `master` in `F:context.md`, `plan.md` and the plans of 07.1 to 07.5 found no such line. `F:plan.md` says that after each merge the branch starts again from the new default branch |
| U2 | "Agreed with the factory phase" (the three Python files; the two skill texts) | No record found in the factory documents |
| U3 | `done` means that nothing of the chat runs in the background | [ran] Two chats were listed `working` while `agent read` said `done`, which fits. Two listed `done` had no read state. Help: `list` reports the last state Orca knows, which may differ. A subagent in the background was not tried |
| U4 | `updatedAt` is since when the chat is idle | The field exists (ages of minutes to days on `done` chats). Its meaning is documented nowhere read |
| U5 | A chat gone from the list is `stopped` | `orca agent show --help`: a closed one shows no place. The list carries `truncated`. A restart of Orca was not tried |
| U6 | The leading chat always has `ORCA_AGENT_SESSION_ID` | [ran] Set in this native chat. Terminal agents, Codex and agy chats not tried |
| U7 | `orca agent list`, `show`, `read` work from the panel's worker | The worker may start programs and already starts Orca's CLI (`A:orca/src/run.ts`, `openPanel`). These three were run from a shell only |
| U8 | Orca's rows cannot be removed by Apex, and will show a readable title | [inferred] Apex sends the mail; not sending it removes the row and also the wake. Whether one row shows its subject was not seen |
| U9 | The reader can bring a type check of `orca/` and `orca-ui/` with its job | [read] `A:orca/tsconfig.json:2` extends `./.orca/types`, which is git-ignored and written by `orca plugin types`; a runner has no Orca. `orca-ui/package.json` has no `typescript`. No plan says how |
| U10 | `lead.model` and the state `paused` have a source | Neither `panel-shape.md`'s table nor `waits-for-you.md` names one. `orca agent list` has no model |
| U11 | One reading takes under a second | [ran] `wave list --json` 0.3 s, `orca agent list` 0.49 s, `agent read` 0.44 s: about 1.2 s if run one after another, about 0.5 s side by side. 200 agents not measured |

## 4. True

| Claim | Evidence |
|---|---|
| None of 07.1 to 07.5 changes `cost.py`, `plan.py` or `state.py` (nor `commands/stage.py`, `commands/state.py`, `core/stages.py`) | [read] their `files` lists; [ran] `git diff --name-only` of the factory branch so far |
| `panel.py` can go after the pull request after 07.4, which holds 07.1, 07.3 and 07.4 | [read] merge table of `F:plan.md` |
| The test `read by today's commands` runs `apex panel` | `F:07.3/plan.md:8` |
| 07.4 changes `skills/execute` and `skills/heal` in the text about issues | `F:07.4-issue-to-pull-request/plan.md:170` |
| An installed Apex refuses an unknown task key | [read] `plan.py:238-239`; `apex plan lint`, and `wave new` through `load_plan` (`prepare.py:426`) |
| Session files are named by the harness's id and allow no other key | `state.py:383, 415` |
| A failing run writes a `stage` row itself, without the command | `run.py:1802-1815` |
| `apex pr wait` lasts at most 25 minutes by default | `A:lib/apex/commands/pr.py:48` |
| `asking`, `ask_since` are in `state.json`, only with an orchestrator, not in `wave list --json` | `run.py:303-304, 554, 609` |
| `orca agent list` gives no Claude Code id and no start of a state | [ran] keys: `agent, hostId, kind, lastAssistantMessage, orcaSessionId, paneKey, repo, state, title, updatedAt, workspace, worktreeId` |
| A heal's date is its `Closed:` line; a given-up heal has the same | `state.py:50`; `A:skills/heal/SKILL.md:17` |
| 130 pull requests, 14 heals, none twice | [ran] against GitHub: all 130 merged, each named in its `status.md` or by its branch |
| The branch name finds one heal of 16 | [ran] 23 merged heads, all Plasma v2/07 |
| Phase branches began `fwx/`, later `apex/` | [ran] merged heads that name a phase |
| The events of a run are text without a time | `run.py:392-400` |
| The sample's names are invented; one heal in it has pull requests | [ran] no `plasma`, `apex`, `fwx`, `forge`, `marshal` in it; `v2/heal/07` has 3 |
| Issue 134 is about a close over two repositories | [ran] one close overwrites the records of the other |

`status.md` and the new `Pull requests:` line. Readers: `state.heal_open` (`state.py:217-220`), which matches only the title and the `Closed:` line under it, so a later line is safe [inferred]; through it `apex phase list` (`commands/state.py:143`); `skills/recap` and a person as prose; `apps/webpage/.../fix-something-small.md:63-86` and `templates/heal/status.md` describe the file. A search of the Plasma engine, scripts and hooks for `status.md` matched nothing. Each of the 15 closed heals has one line of text under `Closed:`, none a `Pull requests:` line yet.

## 5. The findings of the first report

| Finding | Now |
|---|---|
| `wave list` lacks `asking` | Answered |
| Title belongs in `plan.py`; 07.3 does not read it; guide lists no task keys | Answered |
| `orca agent list` has no "since" | Answered in part: `updatedAt` when `done`, `null` while working (U4) |
| Run events have no time | Answered wrongly for questions (F3) |
| Removing `apex panel` breaks 07.3 | Answered |
| No CI for the TypeScript | Answered in part: a type check and its job. Its ground is missing (U9). **Tests** (`orca plugin test`) and `npm run check` still run nowhere |
| Pin cannot move while a run is open | Open: listed in `corrections.md` for the plan and in `premortem.md` |
| Sample holds real names | Answered |
| Heal dates, `cancelled`, sample heals | Answered |
| Branches before the rename | Answered wrongly: see F4 |
| "Only way" for a card | Answered |
| No program but `alive` | Answered wrongly (C4) |
| `lead` source | Answered by `waits-for-you.md`, with new faults (F1, F2, C2) |
| Click on an agent looks in the newest run only (`worker.ts:171-183`) | Open |
| A chat cannot be addressed: not tried here | Open |
| Nothing makes the card; Apex needs no Node | Open |
| Verdict tests run by hand (no test workflow in `D:`); design plugin has no pin and is a linked checkout | Open |
| Font: `build.mjs` checks three files; licence in `NOTICE` | Open, the first listed for the plan |
| Website and README describe the old sidebar | Open, listed for the plan |
| Status chip, keyboard keys, `sidebar.action` and its tests, `orca-plugin.json` description (critical) | Open |
| Any `package.json` change is critical | Open, and now sure to happen (below) |
| Shared files with 07.1 to 07.5 | Answered for the two skill texts only |
| `context-whole-project.md` says 2 `cost.json` | Open, harmless |
| `apex panel` "did not answer in 15 s" twice in the plugin log | Open |

## 6. Touched by the changed lines, not named in `context.md`

**The note of the leading chat**
- [read] `apex stage` is `commands/stage.py` and `core/stages.py:72-73`; making a phase is `state.py` (`new_phase`); attach is `commands/state.py` (`cmd_use`, and `cmd_resolve:112-113`). So not `state.py` alone. Floors [ran]: `core/stages.py`, `state.py` high; the two commands medium. Tests of state and stages, and the guide.
- [read] If the note is a `*.json` in the sessions folder, `cost.py` (`SESSION_FILE`, line 266) and `state.cancel_phase` (877-901) read it as a session.
- [inferred] 07.7 ports state and plans to TypeScript, so the note and `title` move too.

**The heal line**
- `skills/heal/SKILL.md` step 8 (step 6 holds the issue text that 07.4 changes), `templates/heal/status.md`, the website page, guide 614-618.
- Writing the closed heals once edits 14 `status.md` files in two document branches, 7 of them Plasma's. `A:AGENTS.md` rule 4 allows a hand edit of `.apex/` only where a skill says so; rule 8 bounds the phase's scope.
- `<owner>/apex#71` needs title, URL and date from a second repository; the reader asks by branch in one.

**The readable mail title**
- [read] Subjects are written at `run.py:571, 604, 687, 1109, 1426, 1827` and `close.py:260`; described at `run.py:59` and `skills/execute/references/executing.md:8`; `tests/test_wave_run_steer.py` matches them. Both Python files are high, and 07.1 changes both (`run.py` also 07.5).

**The type check and its job**
- `.github/workflows/checks.yml` (critical; 07.1 adds a `TypeScript` job for `src/` there), `orca-ui/package.json` and its lock (critical by `trusted_edits`), the source of the Orca types, `orca/.gitignore`. [inferred] The reader's pull request therefore waits for the owner.

**The removal of `apex panel`, a later pull request**
- `routes.py:22`, `commands/panel.py`, `tests/test_panel.py`, the guide (575-589), `apps/webpage/.../commands.md:363-375`, the 07.3 test.

**Other**
- `orca agent read` hands the reader the chat's text; rule 4 of the shape keeps questions out of the output.
- Success 7 and the parts in other repositories: `A:.claude/apex.json` names no `project.repos`, so a plan cannot set `repo` for them (`plan_form._repo_names`).
- Shared with 07.1 to 07.5 and not named: `docs/agent-guide.md`, `lib/apex/routes.py`, `AGENTS.md`, `NOTICE`, `playbooks/orchestrating.md`, `commands/wave.py`, `execute/{run,close,prepare}.py`, `.github/tags.json`, `checks.yml`.
- ADRs: Apex has none; no new Plasma ADR applies beyond 0027, 0030 and 0031.

## Files read and commands run

- This phase: `context.md`, `audit.tsv`, `premortem.md` (head and failure reasons), `research/{corrections,waits-for-you,heal-pull-requests,panel-shape,council-approach}.md`, `panel-sample.json`.
- Apex: `commands/{stage,state,pr}.py`, `state.py`, `core/stages.py`, `execute/{run,orca,cost,prepare}.py` (in parts), `plan.py`, `skills/{heal,wayfinder,execute}`, `orca/{tsconfig.json,.gitignore}`, `.claude/apex.json`, the `status.md` of all 16 heals.
- Factory phase: `context.md`, `plan.md`, plans of 07.1 to 07.5 (searched), 07.7 (lines), its `audit.tsv`; the factory branches' file lists.
- Ran: `orca agent list`, `show`, `read` (keys and states, no text shown) and their help; `gh pr list --state merged` on both repositories (537 and 102); `gh issue view 134`; scripts over the run states.

No test suite was run. Nothing was tried in Orca's window.
