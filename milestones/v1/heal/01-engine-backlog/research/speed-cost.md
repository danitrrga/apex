# Speed and cost: what the runs say

Scope: DTC-299, 307, 308, 310, 334, 335, 338, and 349, 366, 367 from the time side. Engine read at 9f6ce5e. Read only: no wave, worker or probe session was started.

## Verdicts

| Issue | Verdict | The number that decides |
|---|---|---|
| DTC-299 cheaper worker start | **Do** (partly done, and part of what was done does not work) | A start is 45-64k tokens; the 46 review workers started since the "no MCP" change all still loaded 74-200 MCP tools. Fix: about $18 of $154 in phase 14, $3-4 in a phase the size of 17-19 |
| DTC-307 Gemini executors | **Close** | 3 of the 13 Gemini seats that were not cut with their run died without a report, including both on 12-19. Its own condition (quota headroom) is not met |
| DTC-308 `fwx brief` | **Close** | 4 hand-written brief files in four phases; all hand prompts together are about $0.2 of output a phase |
| DTC-310 cache read weight | **Close** | No plan reading after 11-21, whole percentages only, and no pending change depends on the answer |
| DTC-334 record / inspect / decide commands | **Close** | Reads of run files fell from 4.3 to 2.8 per run (phase 17 to 14) |
| DTC-335 four council details | **Close** | Detail 4 is already built; the evidence for 1 and 2 did not appear in five phase 14 closes; none seen for 3 |
| DTC-338 seven speed items | **Close**, one half-item kept as a note | Best remaining item (parallel fixers) helps one phase of four; the scheduler saves 0-38 min a phase |
| DTC-349 / 367 full context, no commit | **Close** both | 0 compactions since the file cap; the 2 before it were one 57-file task |
| DTC-366 shared hub file | **Close** | 1 wave would have merged in phase 14, saving about 2 minutes |

New, not in any issue: a review seat that leaves one untracked file loses its whole review (27 min and $2.92 in the last close). See change 2.

## Data and method

- 39 runs started 12-14 or later (phases 17, 18, 19, 14) out of the 82 in `fwx wave list`. Earlier runs were left out: older engine.
- Minutes: modification times of the numbered step files in `.git/fwx/runs/<run>/`, with each worker's `started` from `state.json`. A step's minutes are the time since the previous step.
- Tokens: each worker's transcript, matched by worktree and start time, priced with `execute/cost.py` (API list price: a weight, not what the plan charges).
- Start composition: the `api-request-shape` and `attachment` records of 175 worker transcripts. Characters are turned into tokens at the measured 2.8 characters per token; the parts add up to 95-96% of the request.
- Tool minutes: time from a tool call to its result.
- Scripts and raw output: the scratch folder `lane2/d/` (`ds.py`, `agg.py`, `start.py`, `sched.py`, `tests.py`).

## 1. Where the minutes go

Wall-clock minutes inside runs:

| Phase | Runs | Total | Executors | Fixers | Review seats | Merge + gate/CI | Verifier |
|---|---|---|---|---|---|---|---|
| 17 | 7 | 252 | 19 | 63 | 106 | 58 | 5 |
| 18 | 2 | 256 | 92 | 114 | 29 | 19 | 2 |
| 19 | 6 | 135 | 73 | 21 | 29 | 11 | 1 |
| 14 | 24 | 1124 | 548 | 332 | 132 | 108 | 3 |
| **All** | **39** | **1767** | **732 (41%)** | **530 (30%)** | **296 (17%)** | **196 (11%)** | **11 (1%)** |

Part against close:

| | Executors | Fixers | Review seats | Merge + gate/CI | Verifier |
|---|---|---|---|---|---|
| Parts (29 runs) | 732 | 436 | 76 | 173 | 6 |
| Closes (10 runs) | 0 | 94 | 219 | 23 | 6 |

**Top 3 by minutes: executors 732, fix rounds 530, review seats 296.**

- **What is inside the first two.** Local test runs are about 704 of the 1,370 executor and fixer worker-minutes (51%). In phase 14: 277 of 642 executor minutes and 184 of 307 fixer minutes. By suite (a call naming several files counts for each): `test_guard_tool_use` 83, `test_wave_review` 61, `test_fresh_install` 60, `test_doctor` 56, `test_new` 54, `test_guard_mutants` 49, `test_close_loop` 43. This is the largest lever found, and it belongs to DTC-333 and DTC-328.
- **Barrier idle** is 415 worker-minutes, but that is not wall-clock: see item 7 of DTC-338.
- **CI wait** is small: a final gate takes a median 3.2 min in phase 14 and 6.9 in phase 17.
- **Waiting between runs** (gaps of 2 h or less, so nights are out): phase 14 had 208 min after `needs-owner`, 36 after `failed`, 44 after `done`; phase 17 had 36, 57 and 52. How much of a gap was a person and how much the orchestrator cannot be told from the files.

## 2. Where the tokens go

Workers, $ at list price:

| Role | 17 | 18 | 19 | 14 | All | Share |
|---|---|---|---|---|---|---|
| Executor | 2.05 | 6.88 | 6.30 | 81.72 | 96.95 | 47% |
| Fixer | 3.36 | 3.55 | 1.00 | 32.12 | 40.04 | 20% |
| Reviewer | 12.04 | 4.42 | 2.86 | 18.38 | 37.71 | 18% |
| Security seat | - | 2.46 | 1.22 | 10.38 | 14.06 | 7% |
| Second seat on Claude | 0.26 | 1.58 | - | 7.72 | 9.55 | 5% |
| Verifier | 1.49 | 0.47 | 0.33 | 1.62 | 3.92 | 2% |
| Recheck | - | - | 0.53 | 1.58 | 2.11 | 1% |
| **Total** | **19.20** | **19.36** | **12.24** | **153.52** | **204.34** | |

Gemini seats have no price. The orchestrator's main chat, inside the same span, cost $19.60, $10.84, $13.58 and $65.47, about $0.07-0.09 a call.

### The start of a worker (tokens, average)

| Part of the first request | Executor/fixer, 17-19 | Executor/fixer, 14 | Review roles, 14 |
|---|---|---|---|
| Built-in tool schemas | 15.3k | 15.3k | 15.4k |
| MCP: schemas, tool names, instructions | 6.7k | 10.9k | 10.5k |
| Skill listing: bundled and vendor | 6.2k | 6.2k | 6.5k |
| Skill listing: global | 3.1k | 3.7k | 0 |
| Agent body and brief pointer | 6.7k | 6.9k | 3.5k |
| AGENTS.md | 4.3k | 5.0k | 5.4k |
| Memory index | 1.8k | 2.3k | 2.5k |
| Agent listing | 2.8k | 2.8k | 2.8k |
| System prompt | 2.8k | 2.8k | 2.9k |
| **Measured total** | **52.5k** | **58.9k** | **52.6k** |

The start, written once and re-read on every later call, was $42.78 of phase 14's $153.52 (28%).

### What `prepare_worker` switches off today

| Switch (`execute/orca.py`) | Works? |
|---|---|
| 5-minute cache for every role (`:457`) | Yes: no worker wrote at one hour |
| Plugins off, review roles only (`_lean`, `:435`) | Yes: the context7 tools are gone |
| Global skills off, review roles only (`:440`) | Yes: listing went from 61-114 to 41-42 skills |
| Project MCP servers off, review roles only (`:436`) | **No.** All 46 review workers since 9610ce8 (12-14 18:53) still list the servers |

The review start fell from 51k to 45k, then rose to 55k from 12-19, when two more servers appeared. Probable cause: the two keys on `:436` only cover servers of `.mcp.json`, while most of these are registered elsewhere; I did not read that store. `tests/test_worker_settings_link.py:195` checks the keys that are written, not the effect.

What workers actually used: in 175 workers there were no calls to `Agent`, `Workflow`, `ScheduleWakeup`, `AskUserQuestion`, `ListAgents`, `ReportFindings` or `ShareOnboardingGuide`. No executor or fixer called `Skill`; 2 reviewers did. MCP tools were called 3 times by executors and 5 times by review roles.

### DTC-299: what is left, in $ per phase

| Cut | Tokens per start | 14 | 17 | 18 | 19 |
|---|---|---|---|---|---|
| Review roles: MCP servers really off | 5-10k | 2.23 | 0.59 | 0.47 | 0.26 |
| All roles: unused built-in tools and the agent listing | 12.9k | 9.70 | 2.01 | 2.07 | 1.48 |
| All roles: bundled skills | up to 6.2k | 4.66 | 0.97 | 1.00 | 0.71 |
| All roles: memory index | 1.8-2.3k | 1.73 | 0.28 | 0.29 | 0.21 |
| **Sum** | | **18.32** | **3.85** | **3.83** | **2.66** |
| Not proposed: executors without MCP or global skills | 10-15k | 7.88 | 0.44 | 0.70 | 0.63 |

The last row is left out because an executor of another project may need its servers, and these runs are all of one repository with no UI task.

## 3. DTC-338, item by item

| Item | State | Minutes per phase | Verdict |
|---|---|---|---|
| 1. Two seats on a critical phase | Not built: `review.seats` gives three | 0: seats run side by side and security was never the slowest. $3.5 a phase | **Drop.** In close 14-07548 the only 2 findings to fix came from the security seat |
| 2. Silent Gemini seat falls back | Built for a dead seat (`run.py:754`, `:1416`) | 0 since 12-14: the two dead seats of 12-19 were replaced within about a minute. The 20-minute silent wait was phase 17 | **Drop** |
| 3. Review beside CI | Not built | 3 in phase 19, 9 in phase 14 (the gates between a fix and its recheck) | **Drop**: reviews heads whose gate may be red |
| 4a. No verifier for 1-3 findings | Not built | Under 1: all verifiers together are 11 min and $3.92 in four phases | **Drop** |
| 4b. Parallel fixers | Not built: one brief per pass (`review._fixer`) | At most about 75 in phase 14 (6 passes with 7-14 findings over 5-10 files, 155 min, halved); 0 in 17-19 | **Not now.** Large effort, conflict risk, and more than half of a fixer's time is local tests that would compete |
| 5. Reuse a seat across runs | Finished closes only (`close._reuse`) | 0 since phase 18: the five phase 14 closes were at five different heads. Phase 17 lost 11 min and $2.08 once | **Drop** |
| 6a. No full CI on intermediate parts | Not built | About 3 per part | **Drop.** 12 of the 25 final gates of phase 14's parts were red |
| 6b. The 40-line part report | No 40-line rule found in the skills or templates | - | **Drop** |
| 7. Dependency scheduler | Not built | 38 in phase 14 (3% of its run time), 8 in 19, 0 in 18 | **Drop**: a rewrite of the run loop for 0-3% |

Item 7, simulated from each plan's `depends_on` and the measured durations, cap 5, same-file tasks kept apart:

| Plan | Waves | Executor min with waves | With a scheduler |
|---|---|---|---|
| 14.1 | 7 | 160 | 160 |
| 14.2 | 5 | 50 | 42 |
| 14.3 (T4 has no duration) | 4 | 69 | 69 |
| 14.4 | 1 | 34 | 34 |
| 14.5 | 6 | 188 | 158 |
| 18 | 5 | 90 | 90 |
| 19.1 | 4 | 59 | 51 |

## 4. The evidence-only issues

- **DTC-307.** Of 16 Gemini seats, 10 finished, 3 ended with no report and 3 were cut with their run. A finished one ended on average 3.9 min after the slowest Claude seat. Fallback still covers the council seat only (`run.py:748-761`), so a Gemini executor that hits its quota would fail the run.
- **DTC-308.** The orchestrator chats of the four phases hold 4 hand-written brief files (15k characters), no heredoc brief, and 70 subagent prompts (97k characters, about 35k tokens, about $0.7 in all).
- **DTC-310.** 25 session files hold plan percentages, dated 11-04 to 11-21, one reading each, so there is no before and after. At list price, cache reads are about 70% of phase 14's orchestrator cost. Reopen only if someone proposes changing keep-warm.
- **DTC-334.** Calls that match a record: 6, 4, 4 and 11 (phases 17, 18, 19, 14); that read run files: 30, 5, 8 and 67. My pattern is wider than the one in phase 19's `value.md`, so compare only within this row. Phase 14 had 24 runs. Its 11 record calls cost about $0.9 in all.
- **DTC-335.** (1) No resumed close re-seated the same head after phase 18. (2) No close went past two passes and no second pass had a finding to fix. (3) No case seen in 3 rechecks, which is weak evidence. (4) Built: `seat_of` in `review.py:300`, used at `:188`.

## 5. DTC-366, 349 and 367

**DTC-366.** By declared `depends_on`, 14.1 needs 6 waves instead of 7: T8 (1.9 min) would join T2. 14.2, 14.3 and 14.5 need exactly the waves they had. 14.4 ran its four tasks in one wave. Of the 26 dependencies in 14.1, 14.2, 14.3 and 14.5, 20 also share a file, so some may exist only because of it. If the three in 14.2 that share only `forge/cli.py` were such a case, up to 3 more waves and about 14 min would go.

**DTC-349 / 367.**

| Since 12-16 | Count |
|---|---|
| Compactions | 2, both 14.1/T1 (57 files) at 367-369k tokens, before the cap |
| Compactions after the cap (planner rule 8ab434f, 12-16 20:33; `plan_form.py:42`: warn at 12 files, refuse above 25) | 0, with contexts up to 464k under the 800k window |
| Workers ending with no commit | 6: three fixers of about a minute in close 14-3a3ed35, two quick `failed` attempts of 14.3/T5, one fixer whose cause was outside the code |
| Long executors with no commit | None ended so. The latest first commit was at 21 min (the 57-file task) |

A nudge would have changed nothing in these runs.

## Changes worth making

1. **Make the lean start real (DTC-299).** `execute/orca.py`, about 6 lines.
   - Replace `:436` with `settings["allowedMcpServers"] = []`. The Claude Code settings reference says an empty merged list blocks every server a user adds, in any settings file.
   - In `prepare_worker`, for every role: `disableBundledSkills: true`, `autoMemoryEnabled: false`, and `permissions.deny` extended with the seven unused tools named above. A bare tool name in deny removes it from the context.
   - Saves about $18 in a phase like 14 and $3-4 in one like 17-19. I expect little wall-clock gain and did not measure one.
   - Risk: low. Not proven live: that the vendor skills leave the listing with the bundled ones, and that denying `Agent` removes the agent listing.
   - Control: read `api-request-shape` of the first worker after the change and fail if any `mcp__` tool is there. That check would have caught the current gap.
2. **An untracked file does not void a review.** `execute/guard.py:119`: `-uall` becomes `-uno`, with the case in `tests/test_guard_stray_mode.py:56` turned round.
   - In close 14-a565995 a seat left one untracked file; its 33-minute review was discarded and redone: 27 min and $2.92. That is 1 of the 3 closes since 12-14 that passed after a fix.
   - Risk: low. The seat's worktree is detached and never merged; edits to tracked files and a moved HEAD still count. Whoever owns DTC-305 and 377 should agree first, since it relaxes a guard.
3. **Give test speed the priority (DTC-333, DTC-328).** About 704 worker-minutes in four phases, more than every item of DTC-338 together. The change belongs to the lane that holds those issues, and I did not estimate how much of it can be removed.

## Not measured

- Wall-clock effect of a smaller start, and any effect on the quality of the work.
- Gemini's tokens, and the real weight of any of this on the plan's quota.
- How much of a gap between runs was the owner.
- Phase folders 14-19 are no longer in the checkout, so `fwx wave cost --phase` refuses them ("is not a folder"). The same functions were run on the transcripts instead, and plans were recovered from what executors had read. 14.4's plan was only recovered in part; its waves come from the run.
- Projects other than forge and fwx.
