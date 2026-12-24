# Why `fwx wave run` runs failed or stopped, and what still lives

Read on 2026-12-21 against fwx master `9f6ce5e`. Source: the 82 runs of `fwx wave list --json` (36 done, 28 failed, 18 needs-owner) and each run's folder,
`<forge>/.git/fwx/runs/<run>/`. "J8" below is that folder's `8-<step>.json`. Commits marked `forge` are in forge's history, the others in fwx's.
Wall time is start to the last step before the cleanup. Worker minutes are report time minus start, so a worker with no report counts zero: they are floors.

## Still live, ranked

| # | Cause | Runs it ended | Fix | Size |
|---|---|---|---|---|
| 1 | A green gate ends `needs-owner` because the diff edits a check file | 6 | delete the stop | about -15 lines of code |
| 2 | One repair budget of 2 for the whole run, and a red gate after `--fix` charged to the review rounds | 3 of the 6 red-gate stops | count since the last green merge; drop `not keep` | about 4 lines |
| 3 | The council seat out of quota waits for a person | 1 or 2, and a hand step in 24 runs | stop the seat on that escalation: the existing fallback takes over | about 8 lines |
| 4 | forge's CI job `Linux dry-run unchanged` cannot be cured by a commit | in 4 of the last 5 red-gate stops | forge's `checks.yml`, not fwx | a forge issue |
| 5 | The guard stops on a default branch moved back to pushed history | 1 | accept a ref that `origin/<default>` already contains | 2 lines |

Everything else is fixed on master, or happened once (table at the end).

## 1. "The diff edits what the checks take as good" (6 runs, not 7; latest 12-19)

**Trigger.** `lib/fwx/execute/integrate.py:228`: on the FINAL merge, after the gate is green, a non-empty `trusted` gives `next: owner`, and `run.py:1375` ends the run.
The gate had passed in all six.

| Run | Stopped at | File | Next run on the branch |
|---|---|---|---|
| `15.1-gate-and-arming-f7384e7-1` | J4, last wave | `review-gate.yml` | 1 min later |
| `14.1-model-e677d1b-4` | J1, `--from gate` | `checks.yml` | 2 min |
| `14-one-package-close-dc4088e-1` | J10, close, after fix round 2 | `checks.yml` | 4 min |
| `14.3-fwx-repository-ffa20f6-1` | J22, last wave | three workflows | next part, two days later |
| `14.4-hardening-ff9ddc5-1` | J10, last wave | `bin/forge` | 60 min |
| `14.5-distribution-cd2206e-3` | J1, `--from gate` | two workflows | 14 min |

**What it costs.**
- In a part run nothing was left to do: the review belongs to the close (`run.py` `execute`, last line). A finished part is reported as a stop.
- In a close run it cuts the review loop. `dc4088e-1` fixed nine findings, the gate passed, and the re-check never ran. A run that is not `done` cannot be reused
  (`close.py` `_reuse`), so a later close reviewed again from the start. That run had used 6 workers and 47 worker minutes.
- The written way out does not work. `skills/execute/references/executing.md` says to ask, note the answer and run again; the rerun is `--from gate`, which keeps
  the run's base and stops at the same line. The orchestrator can only ignore the stop, and in four of the six the next run began within 14 minutes.
- It depends on the base, not on the pull request: `14.4-hardening-726da92-1`, a `--fix` run on the same branch from a later base, ended `done` (its J2 has `trusted: []`).

**Does it protect anything the pull request does not?** Not for a GitHub project. The same function decides `critical` in the close's parcel (`review.py:116`), in the labels
(`commands/tags.py:146`), in the arm (`core/arm.py:51`) and in the gate (`gate/review_gate.py:112`), and `critical` means two seats, the security lens and the owner's
merge. forge's gate prints `checks: NOT RUN, NOT ARMED` when no recipe is committed (`review_gate.py:109`), but the close's labels come from the local recipe and a label only
raises. Forge's catalogue also lists `bin/forge` and `.github/**` as critical. Without a GitHub origin there is no pull request to hold: the parcel is still critical, and the
owner merges by hand.

**Precedent.** The twin stop, on a protected path, was already removed for this reason (`executing.md`: "a `protected path` no longer stops a run").

**Fix: delete.**
- `integrate.py:228-229` and `run.py:1375-1376` (with `ok` true, `owner` has no other source).
- `result["trusted"]` then has no reader, so its computation goes too (`integrate.py` around 596-603, and `_show`), with its cases in `test_wave_integrate.py`. Keep `protected`: `facts.py:100` reads it.
- The words in `close.py`'s docstring, `run.py:66` and `docs/agent-guide.md:466`.

**Value:** six stops in seven days, three of the six part runs that did not end `done` since 12-17. **Risk:** low. A part that weakens a check goes on to later parts on a gate it weakened; the close
reads the whole diff and the owner merges. Paths-only reading of `package.json` elsewhere is stricter than the exact comparison deleted here.

## 2. Red gates: "mechanical limit exhausted" (4 runs) and "rounds exhausted" on a gate (2 runs)

| Run | Steps | What was red | Could a fixer fix it? |
|---|---|---|---|
| `19.1-pr-and-close-10e0a14-1` | lint, ok x3, gate, gate, stop | two fwx tests, then one | Yes for the first. The last was a flake: CI run 49683105215 failed on attempt 1 and passed on attempt 2, same commit; the rerun `-2` was green at once |
| `14.5-distribution-cd2206e-1` | lint, ok, conflict, ok x4, gate, stop | three engine shards, Windows portable, dry-run | Yes, all but the dry-run, but **no fixer was started**: a lint slip and a conflict, both cured long before, had used the budget |
| `14.1-model-e677d1b-3` | gate x3, stop | 23 test files, then a few, then gitleaks and one shard | Mostly, and it was shrinking. gitleaks no: a planted key was in history (forge PR 430 ignored it) |
| `14-one-package-close-3a3ed35-1` | findings, gate x4, stop | dry-run and one shard, then dry-run alone x3 | The shard yes. The dry-run no: two fixers made no commit and the same CI run was read again (J11, J15, J18, one head) |
| `14.2-two-homes-8bc97db-1` | `--fix`, gate, stop (4/3) | `test_framework_tags_row.py` | Yes (forge PR 432 changed that test), but **no fixer was started** |
| `09.1-start-0927607-1` | gate, gate, stop | one fwx test, a flake by the fixer's report | No: `fix-3` made no commit and wrote that a rerun was the next check |

Two defects in the counting, both on master:

- **The budget is the run's, not the failure's.** `integrate.py:622` counts every mechanical round since the run began. A long run is punished for early slips it cured.
  Fix: count only the rounds after the last `integrate` step with `ok` true, as `steps` already carries them. Each failure still gets two fixers, and waves are finite, so it ends.
- **The first red gate after a finding's fix is charged to the review rounds.** `run.py:1383` needs `not keep`, so a `--fix` run is never mechanical at that point. The four `--fix` runs
  of phase 14 on 12-17 show it: 1/3, 2/3, 3/3, then `4/3` and a stop. The findings had landed (`findings_check` ok), so the gate is a CI repair.
  Fix: drop `not keep and`; the `findings_check` condition already separates the other case. `test_close_loop.py` `case_ci_red` expects the old count.

**Value:** it would have avoided `14.2-8bc97db-1`, given `19.1-1` a third fixer, and saved `14.5-1` one relaunch (it would still have met the dry-run job). **Risk:** low, at most two
more fixers per failure.

**Not proposed:** an automatic CI rerun. Two flakes in 82 runs, and since heal 16 the fixer can ask the orchestrator, who reruns the job; the gate reads the newest attempt (seen in `19.1-2`).

**Already fixed here:** a fixer that says `no code change cures this:` now ends the run at once (`e4d89dd`, DTC-415; seen working in `14.5-distribution-cd2206e-2`, 18 min instead of two empty rounds).

### The dry-run job (forge, outside this heal)

It was red in `14.1-3`, `14-close-3a3ed35-1`, `14.5-1` and `14.5-2`: 9 red gates. It passes only when the pull request has the label `dryrun-change` and a body quoting each line, both
read from the push event (`.github/workflows/checks.yml:269-279`), so neither a commit nor a rerun of the job cures it. Smallest fix, in forge: read the label and body live from the API, so a rerun is
enough. It edits `.github/`, so the owner merges it. File it as a forge issue.

## 3. The council seat out of quota

Orca now parks a worker that hits its usage limit and sends an escalation ("Orca continues this worker by itself at ..."). It is in the `told/` folder of 24 runs, from 12-08 to 12-19.
The run forwards it as a question (`run.py:543`, `steer`), marks the worker `asking`, and so pauses its limit for up to three times 60 minutes (`run.py` `poll`, `ask_limit`). Past that the whole run
fails. The fallback to Claude exists (`run.py:1407-1420`) but starts only when the seat ends `failed` or `stopped`, and nothing in the engine stops it.

- `15.1-gate-and-arming-05bcbba-1` failed this way: both Opus seats had reported and the council ran past its limit.
- `14-one-package-close-726da92-1`: the seat was parked with "Resets in 80h33m". The run's process ended within eight minutes; why is not recorded.
- `14-one-package-close-07548d1-1` and `-a565995-1` went on because the seat was stopped within a minute. I infer the orchestrator did it: no engine path does.

**Fix:** in `steer`, when the message is an `escalation` of a council seat whose agent is not Claude and its text says `hit its usage limit`, call `orca.stop` and do not forward it. The next poll sees
`stopped` and the fallback runs. **Value:** high, the quota is often out. **Risk:** it matches Orca's words; if they change, the run behaves as today.

## 4. "Rounds exhausted" on review findings (DTC-368): do nothing

Each finding that asked for a fixer in round 2 or 3 was dated with `git blame` at the reviewed head, then read against the fix.

| Run | Fix introduced it | Fix was incomplete | Old code, not mentioned before |
|---|---|---|---|
| `09.2-team-fwx-b6ad6da-1` | 0 | r2-F1 | r2-F2, r2-F3, r3-F1, r3-F2 |
| `16.1-spawn-layer-f7384e7-3` | r2-F1, r2-F1.x, r2-S1 (one defect, three seats), r3-F1 | 0 | 0 |
| `17-cost-summary-f0252ab-1` | r2-F1.x, r2-F2.x | 0 | r2-CO1, r2-CO2 |
| `18-review-at-close-d3e4106-1` | 0 | 0 | r2-F1 |

So of 14 findings, 7 were moving goalposts, 6 came from the fix and 1 was half fixed. None was new work. Three of the four runs had also lost one or two of their three rounds to a lint slip, a
conflict or a red gate, and `16.1-3` began with one spent by an earlier run.

Three merged changes removed the causes: the review runs once, at the close, on its own rounds (`98f2cc35` forge, 12-15); repairs have their own budget (`c2dddbc1` forge, 12-15); round 2 is one
fresh `recheck` seat told to judge only whether each finding is gone and whether the fix broke anything (`review.py:180`, `brief.py:384`, DTC-304).
Since then every close that got to a second pass ended there with nothing to fix (`18-close-926e237-1`, `19-close-5649d6e-1`, `14-close-07548d1-1`, `14-close-a565995-1`). Close DTC-368 with this evidence.

## 5. "The shared git setup changed"

- `17-cost-summary-f0252ab-2`, a `branch.<name>.merge` line written by another session's push: **fixed** by `e557222` (DTC-325); `guard.py` `_tracking` covers it.
- `14.2-two-homes-4f63d2a-1`: **live**. forge's reflog shows a commit made on local `master` at 20:07 and `reset: moving to ef2386ab` at 20:43, while T5 ran. The commit's content (a video
  skill) is not the part's. The run stopped with 7 workers and 63 worker minutes in; the next began 101 minutes later.

The rule at `guard.py:107` is the wrong way round for this case: it stops a move back to pushed history, and passes a fast-forward to a commit nobody pushed.
**Fix:** also accept a new sha that is an ancestor of `refs/remotes/origin/<name>`. **Value:** one stop in 82 runs. **Risk:** very low, that history is already published. Do it only while
`guard.py` is open for something else. I found no stop of this guard that caught a worker's own change.

## All 46 runs

| Cause | Runs | Latest | Workers | State on master |
|---|---|---|---|---|
| Trusted edit | 6 | 12-19 | 22 | live, section 1 |
| Mechanical limit | 4 | 12-19 | 36 | live, section 2 |
| Red gate on review rounds | 2 | 12-17 | 20 | live, section 2 |
| Owner step named by the fixer (`14.5-2`) | 1 | 12-19 | 2 | right stop; the cause is forge's dry-run job |
| Rounds exhausted on findings | 4 | 12-15 | 68 | fixed, section 4 |
| Process gone, retired later | 8 | 12-19 | 26 | mostly fixed, below |
| Reviewer past 1800 s | 4 | 12-13 | 17 | limit is now 60 min (`8b4303a`); one was the quota, section 3 |
| Reviewer report not usable or no reply | 2 | 12-14 | 12 | a rejection is now named (`8b4303a`); one began with the quota |
| Close ended on its first findings | 3 | 12-14 | 12 | fixed: the close now fixes and re-checks (`98f2cc35` forge) |
| Executor report rejected over an `outside` item | 3 | 12-16 | 17 | fixed: sent back to the same worker (`f720de5`), a done report is kept (`bf45a15`, DTC-414) |
| Shared git setup | 2 | 12-16 | 9 | one fixed, one live, section 5 |
| Read-only seat "left changes" (`19-close-4a0aad9-1`) | 1 | 12-16 | 4 | fixed: a file-mode difference no longer counts (`c889a3a`) |
| Orca restarting (`14.1-2`) | 1 | 12-16 | 4 | fixed: retried, then a pause that resumes (`f720de5`) |
| Merge could not run | 2 | 12-16 | 2 | below |
| Other | 3 | 12-11 | 15 | below |

- **Process gone:** `13.2-057f0e1-1`, `09.2-45e3210-1`, `03-5f65ac6-2`, `09.6-24d5fb0-3`, `09.6-bf9e56c-1`, `09-close-133e38d-2`, `16.2-09aae79-1`, `14-close-726da92-1`. Seven are from before a
  run moved into its own Orca terminal (`d39e72e`, 12-14; the close, `4582d08`, 12-16); one since. `wave remove` now retires them (`6dafc22`, DTC-303). Do nothing. I could not check for machine restarts: the
  tool guard refused the event-log query.
- **Merge could not run:** `17-9c36118-1` lost the network and then its worktree was no longer a repository; the local-check fallback it took is gone (forge PR 418, DTC-324), who removed the worktree is unknown.
  `19.2-905188c-1` was the hook of another repository not finding forge; that hook text is still in that project, so it is a setup matter there. Do nothing in the engine.
- **Other:** `03-5f65ac6-1`, a journal that no longer matched on resume (12-08, not seen again); `03-8a3d07f-2`, nothing to execute (a correct refusal); `09.3-04d2c23-1`, stopped on purpose by the orchestrator. Do nothing.

## Not checked

- Linear was not opened: issue keys come from commit messages and the heal's plan.
- No test or wave was run; the fixes are read from the code, not tried.
- Why each of the eight processes ended, and who stopped the two quota seats on 12-19.
