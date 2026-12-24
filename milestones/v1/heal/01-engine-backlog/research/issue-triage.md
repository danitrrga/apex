# Issue triage: which engine issues still hold

Code read: fwx master 9f6ce5e; every `path:line` is that commit (`run.py`, `guard.py`, ... are in `lib/fwx/execute/`).
Runs read: the 82 `state.json` under forge's `.git/fwx/runs/` (36 done, 28 failed, 18 needs-owner, none `active`), named by run id.
Repros: toy worlds of `tests/wave_run_world.py` on an export of 9f6ce5e, on Windows. A "prototype" is a patch on a second export, never on a checkout.

## Verdicts

| Issue | Holds? | Hit a real run? | Verdict |
|---|---|---|---|
| DTC-195 (engine) | yes, in a worse form than written | 25 escalations, 20 seats stopped from outside | FIX |
| DTC-401 | half | 1 run (14.3) | FIX, for the run; no per-task hold |
| DTC-376 | P2, P4, P5 yes; P1 has no harm | never | P2, P4, P5: MERGE INTO 401; P1: WON'T DO |
| DTC-343 | all four | never | F4: FIX (two lines swapped); F1, F2, F3.x: WON'T DO |
| DTC-423 | yes | cannot any more | FIX by deletion; the retry bound: WON'T DO |
| DTC-365 | the mechanism yes, its evidence no | 1 run, other cause | ALREADY SOLVED (fe57b07) |
| DTC-349 | points 1 and 2 no | 1 task | ALREADY SOLVED (8ab434f); point 4: WON'T DO |
| DTC-367 | yes | 1 task, before 8ab434f | WON'T DO |
| DTC-305 | yes | never | WON'T DO |
| DTC-377 | narrower than written | never | WON'T DO |
| DTC-421 | yes | 3 runs, no harm seen | WON'T DO |
| DTC-366 | yes | cost only | WON'T DO |
| DTC-425 (engine) | not a defect | - | WON'T DO here: a new direction, for the owner |

## Fix group 1: an escalation is not a question (DTC-195)

**What happens.** `steer` treats Orca's `escalation` mail as a worker's question (run.py:562-594): it tells the orchestrator to answer with a reply, and sets `asking`, which turns off the idle stop (run.py:971) and stretches the limit to three times the role's (run.py:951-955). Orca's own text for a prompt says "A message does not answer it: a person must, where the worker runs" (run 09.1-start-0927607-1, `told/2.md`).

**Real runs.** The `told/` files hold 28 escalations: 25 "Worker hit its usage limit", all of the second model's seat; 1 "waiting on a prompt" (the case the issue tells); 1 "stopped without reporting"; 1 "no progress". So the prompt is the rare case and the exhausted second seat the common one.
- 20 of those seats ended `stopped` with no reply line, which means something outside the run stopped them. 21 of the 82 states carry a `fallback` text the engine did not write (some say "set by the orchestrator by hand").
- 15.1-gate-and-arming-05bcbba-1 failed on it: "r1-council ran past its limit of 1800 s".
- 14-one-package-close-726da92-1 was left at it: the seat's record has `asking` set and `asked_idle` true, and the process is dead.
- 14-one-package-close-07548d1-1 and -a565995-1 ran after the relay was merged and needed the same outside stop.

**Repro on master.** Second seat parked on a usage-limit escalation: the close ends `failed: r1-review waited past its question limit of 60 s and was stopped` (three times the toy's 20 s limit), no fallback. With the real limits that is 3 hours, then a failed close.

**Smallest change.** In `steer`, before the reply text is built (run.py:572): for `m["type"] == "escalation"`, announce Orca's text once with no reply instruction, keep no `relay` record, set no `asking`; when the worker's agent is not `claude` and the text says "usage limit", call `orca.stop(dispatch)`. The next poll sees `stopped`, and the existing fallback in `reviewers` (run.py:1408-1417) starts the Claude seat. About 7 lines. It matches a phrase of Orca's text; Orca's payload may carry a code, not checked.
Prototype: same world, the seat falls back at once and the closing run ends `done`.

**Test first** (`tests/test_close_loop.py`, beside `case_council_fallback`): the seat's launch posts an escalation "Worker hit its usage limit" and parks. Red today: `failed: r1-review waited past its question limit`. Control: a `question` is still relayed. The fake needs one key, the mail's type (`tests/fake_orca.py:586`).

**The rest of DTC-195 is solved.** Named by run and task: the task title and the child row under the phase worktree (run.py:784, 789; e89045a, 4d31b40). Answerable: the relay for questions (4d059d0). For a prompt, Orca now has `orca orchestration deny --dispatch D --prompt <approval id>`, and the id is in the escalation the run passes on whole.
Overlap: DTC-338 lists "silent-seat fallback" as evidence only. This is that evidence; decide them together.

## Fix group 2: an interrupt is a pause (DTC-401, with DTC-376 P2, P4, P5)

**What happens.** An interrupt ends the run `failed` and releases every worker (run.py:1622-1623), so the only way to stop and later resume was to kill the process. Repro on master: kill, `worker-stop`, `--resume` gives two launches of T1; the stopped worker is judged as a missing report.

**Real run.** 14.3-fwx-repository-ffa20f6-1, journal steps 9-15. What made T5 loop is already fixed: a bad `outside` item no longer rejects a report (bf45a15), a failure no code cures goes to the owner (e4d89dd), and a worker asks instead of failing and gets its answer in place (27a4258, 4d059d0). What is left is the pause itself.

**Smallest change.** No new command. The guard's pause already does all of it: stop the live workers, mark them `paused`, fence, and on resume send each a follow-up (`unpause`, run.py:811).
1. Move the loop at run.py:993-1001 into a method `pause()`; `vet` calls it.
2. In `drive`, `except KeyboardInterrupt` calls `r.pause()`, sets `fenced` and names `--resume` and `fwx wave remove --run R` (the way to drop the run instead). Here `orca.stop` should ask once (`retry=False`): a closing machine must not wait 300 s.
3. Make the follow-up text of `unpause` (run.py:817) general: today it says the git setup changed.

Prototype: interrupt while T2 runs, then resume: `needs-owner: paused by SIGINT, T2 stopped`, state `active`, then `done`, launches `[T1, T2]`, one follow-up. Master: `failed`, nothing to resume.

**What goes with it from DTC-376.**
- P2: the message says `finish` "stops and releases every worker" (run.py:1007). Repro with Orca down: T2 has `released: False`. Word it as the command to run.
- P4: `answered_no` takes an unexpected delivery for a refusal (orca.py:99, repro: `True`). Delete the second half of the line.
- P5: "the batch" at run.py:65-66 and 135.
- P1, WON'T DO: cleanup never removes a worktree with uncommitted or unmerged work (cleanup.py:130-141) and Orca refuses one with a live session (orca.py:396), so only an empty worktree can go. Repro: T2's worktree, which held a commit, was kept.

**No hold for one task.** Waiting on something outside is now a question: the worker parks and its limit does not run, up to three times the limit. For longer, pause the run.

**Test first**: `tests/test_wave_run_signals.py` `case_signal` asserts today's end (failed, released) and changes to state `active`, worker stopped, `--resume` reaches done, launched once. It cannot run on Windows (it says NOT RUN), so add one case that raises the interrupt from a patched `poll`.
**Before the merge, one live probe**: no real run has yet resumed a stopped worker through `unpause` (no state has a `paused` worker), and that `orca terminal send --interrupt` reaches the run on Windows is not checked.
**It also changes** what closing the run's terminal does where that sends SIGHUP: a paused run instead of a failed one.

## Fix group 3: small, no new code (DTC-343 F4, DTC-423)

- **DTC-343 F4.** `close_review` saves the state in `at("update")` before it sets `close_before` (run.py:1485-1486). Repro: with the update call cut, the disk holds `{"step": "update"}` only, so a resume takes the merged head as the old one and skips the gate on it. Swap the two lines. Test first: cut the close inside `wave merge --update`, resume, expect a `--final` merge before the review.
- **DTC-423.** The announcement serves only a run cut before the relay existed. `fwx wave list --json` in forge shows no `active` run and `--resume` refuses any other state, so nothing can reach it. Delete run.py:547-552 and `case_resume_old_steer_state` (`tests/test_wave_run_resume.py:508`). That settles its first two points.
- DTC-423, bound on reply retries: WON'T DO. The question limit bounds it (run.py:951-955), the retry id stops a double delivery, and no run has shown it.

## Already solved

**DTC-365.** The only journal that ever refused a resume is 03-ui-walk-orca-5f65ac6-1, and not because the code changed: steps 11 and 12 are the reports of T5 and then T4, and the resumed run asked for T4 first. That is the order in which parallel tasks end, fixed the next day by `replayed` (fe57b07, DTC-190; `case_resume_order`). The three states that still show a "resumed" line (09.6-docs-branch-24d5fb0-2, 17-cost-summary-9c36118-1, 17-cost-summary-close-78484c7-1) ended for other reasons.
A changed flag does still break a replay (repro: `cannot be resumed`), but a new `wave run` on the same part skipped the merged T1, ran T2 again and ended `done`. The price is the unfinished wave; keyed steps would touch every journaled call.

**DTC-349.** Point 1: lint warns above 12 files and refuses above 25 (`agents/planner.md:40`). Point 2: the executor writes test output to a file (`agents/executor.md:49`). Both 8ab434f. Point 3 is DTC-367. Point 4, WON'T DO: a worker's settings are a copy of the project's (orca.py, `prepare_worker`), so the window already reaches it. Among the fwx workers' transcripts only 14.1's T1 (two attempts) has a compaction; none of the task workers of parts 14.2 to 14.5 has.

## Won't do

- **DTC-367.** Of 99 executors whose commits are found by trailer, the median first commit is at 3 minutes and 5 took over 30, the last of them 14.1's T1 (42 min), before the task cap. None since. Silence is already reported (`STALL_S`).
- **DTC-305.** Repro: a setting in the global config or in an included file is not seen. But a worker has a shell as the same user, so planting a setting gives it nothing it lacks. All three guard stops in the records were false: a branch's tracking line from a push (17-cost-summary-f0252ab-2), the owner's own reset of the default branch (14.2-two-homes-4f63d2a-1, seen in the reflog), and file modes on Windows (19-orchestrator-commands-close-4a0aad9-1). Watching the global config adds more of those. The guard's text already names the one file it reads.
- **DTC-377.** The merges are not exposed: `run_jobs` returns only with no active worker, and `vet` compared after the last one settled (run.py:1060-1095). `make_worktree` does run a planted `post-checkout` (repro), but only without Orca (spawn.py:29-34), and a session run refuses to start without Orca (prepare.py:84-93). With Orca, Orca runs that git call and fwx cannot turn its hooks off. Turning hooks off for the merges would also skip a project's own commit checks: forge's `commit-msg` hook does run there (19.2-cache-tax-keepwarm-905188c-1).
- **DTC-421.** "No run has shown it" is not exact: forge's default branch moved `plugins/fwx/lib` during three runs (09.1-start-0927607-1, 16.1-spawn-layer-f7384e7-3, 17-cost-summary-f0252ab-1), and each `fwx wave` call is a new process. All three ended for reasons that have nothing to do with it (rounds exhausted). A fence would have stopped three runs for no gain.
- **DTC-366.** Three merge conflicts in 82 runs, one of them between tasks. After the planner rule, 14.4 went from the issue's 7 tasks in 5 waves to 4 tasks in 1. The owner's words in the issue are that it is fine not to run them in parallel.
- **DTC-343 F1, F2, F3.x.** F1 needs two closes between one write and the send after it. F2: `wave run` sends no mail on exit 2 either, and the chat reads the exit. F3.x: the mangled path is read only by `_setup_line` (report.py:480), for a failed report.
- **DTC-425, engine side.** The engine already puts each worker under the phase's row with a title. Running read-only seats inside the task's worktree would break `guard.stray`, which tells who wrote what by worktree. The issue itself asks for a discussion first.

## Shared causes

1. **One path for two kinds of mail** (195): questions and Orca's own alarms are handled as one.
2. **Two ways to stop, one resumable** (401, 376): the guard's pause exists and the interrupt does not use it.
3. **Guards against what a worker might do** (305, 377, 421): no true hit in 82 runs, three false ones. Wider guards are the wrong direction.

## Prototype checks

The three groups together, without the reworded messages (P2, P5, the follow-up text) or new tests, add 26 lines to `run.py` and remove 17. On Windows, against that prototype:
- `test_wave_run_steer` (114 checks), `test_wave_run_faults` (51), `test_close_loop` (48) and `test_council_seat` (55) pass.
- `test_wave_run_resume` fails 1 of 72: the deleted DTC-423 announcement, as expected.
- `test_guard` failed `case_pause_cut` (4 of 97) in the full run, first on a timed-out wait while four suites ran at once. Alone, the case passes on the prototype and on master. Run the file again on a quiet machine or in CI.
- `test_wave_run_signals` did not run (Windows). Its cases assert the end that group 2 changes.
