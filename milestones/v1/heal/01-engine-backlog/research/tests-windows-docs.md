# Tests, Windows and docs: DTC-333, 422, 426, 432, 394, 328, 302

Read and run on 2026-12-21 against fwx master `9f6ce5e` (an export with its own git repository, in a temp folder) and forge master `436f393a`. Paths are
fwx's unless they start with `forge:`. "CI" is fwx's green master run 50477538550 (2026-12-19).

## Verdicts

| Issue | Verdict | What is left |
|---|---|---|
| DTC-422 | FIX (test defect) | one clause of an assertion |
| DTC-426 | FIX | delete three lines of the lint |
| DTC-432 | FIX | delete `fwx test`'s redirect, correct the places listed, one owner question (the README's drawing) |
| DTC-394 | FIX two items, drop the other four | the gate script has no test in either repository |
| DTC-333 | WON'T DO | it saves no CI wall time |
| DTC-328 | ALREADY SOLVED | the fallback it was for is gone |
| DTC-302 | FIX (3) in fwx; (1) is forge's and the owner's call; WON'T DO the other six | all eight still hold in the code, (8) in part |

## The suite on this Windows machine

**Partial.** The run was stopped on request because the machine was short of memory. 64 of 73 files ended: 45 passed, 2 failed, 1 not run (77), 16 hit the 600 s limit.
9 were cut or never started: wave_run_redbase, wave_run_resume, wave_run_spawn, wave_run_steer, wave_run_terminal, worker_settings_link, workflows,
worktree_cli, worktree_setup. Other agents ran suites at the same time, so the seconds here measure a busy machine, not Windows.

| File | Result | Cause |
|---|---|---|
| test_verify | `FAIL: TMPDIR inside a checkout: the private folder is outside the repo and gone after the check` | test defect, DTC-422 below |
| test_wave_liveness | `FAIL: live lock holder: wave list says alive` (`pid=7240 dead`) and `FAIL: live lock holder: run.holder: got 'None'` | test defect that only load shows: the lock holder is a child that sleeps 60 s (line 205) and had most likely ended. Run alone: 42 checks pass, 42 s |
| test_wave_run_signals | exit 77 | right: Windows has no SIGHUP, and its SIGTERM runs no handler |
| 16 timeouts | no output (it is buffered until the end) | test_ci_gate, traced alone, moved from case to case and passed 129 checks in 335 s: slow, not hung. **The other 15 were not traced: slow or hung is not proven** |

No engine defect on Windows was found. That is not a clean bill: 24 files have no verdict here (15 timeouts, 9 not run), most of them the wave files.

**CI does not cover this.** `.github/workflows/checks.yml` runs 6 of the 73 files on Windows (sysutil, state, entry, spawn_cleanup, harness_neutral, worker_settings_link).
test_verify is not one of them, so DTC-422's "the Windows runner is green" says nothing about it.

Small fix for the liveness test: the holder waits on its stdin (`sys.stdin.read()`) instead of `time.sleep(60)`; `stop_proc` ends it anyway.

### Seconds per file

Slowest in CI first. `Exit` is this machine's.

| File | Here, s | Exit | CI Linux, s (shard) | CI Windows, s |
|---|---|---|---|---|
| wave_run_steer | not run | - | 72.3 (2) |  |
| close_record | 601.6 | timeout | 72.2 (2) |  |
| wave_run_ci | 601.5 | timeout | 64.0 (1) |  |
| wave_run_core | 601.2 | timeout | 51.3 (2) |  |
| wave_run_resume | not run | - | 42.2 (2) |  |
| guard | 600.7 | timeout | 41.7 (3) |  |
| wave_review | 601.0 | timeout | 41.1 (3) |  |
| close_loop | 601.0 | timeout | 35.9 (1) |  |
| wave_run_faults | 600.9 | timeout | 29.7 (3) |  |
| wave_run_spawn | not run | - | 28.6 (1) |  |
| walk | 601.0 | timeout | 27.1 (1) |  |
| wave_integrate | 600.7 | timeout | 25.2 (2) |  |
| wave_run_terminal | not run | - | 22.7 (3) |  |
| pr | 404.5 | 0 | 22.3 (3) |  |
| wave_prepare | 600.8 | timeout | 18.5 (1) |  |
| council_seat | 600.5 | timeout | 17.2 (1) |  |
| state_cli | 600.6 | timeout | 15.5 (2) |  |
| ci_gate | 601.3 | timeout | 13.8 (2) |  |
| tags_arm | 172.6 | 0 | 11.6 (3) |  |
| linear | 16.7 | 0 | 11.4 (3) |  |
| wave_cost | 600.8 | timeout | 9.5 (3) |  |
| linear_cli | 43.5 | 0 | 8.7 (1) |  |
| worktree_setup | not run | - | 7.9 (1) |  |
| wave_report | 602.6 | timeout | 7.7 (2) |  |
| worktree_cli | not run | - | 7.6 (3) |  |
| docs_branch | 303.3 | 0 | 7.6 (3) |  |
| team_scenario | 600.9 | timeout | 7.1 (3) |  |
| verify | 460.3 | 1 | 7.0 (3) |  |
| wave_brief | 397.9 | 0 | 5.2 (2) |  |
| discuss | 144.0 | 0 | 4.4 (2) |  |
| plan | 35.4 | 0 | 4.3 (3) |  |
| sysutil | 10.8 | 0 | 4.3 (1) | 6.3 |
| wave_run_signals | 26.2 | 77 | 3.2 (3) |  |
| tags_cli | 192.7 | 0 | 2.6 (2) |  |
| plan_cli | 92.6 | 0 | 2.2 (1) |  |
| plan_form | 36.0 | 0 | 1.8 (2) |  |
| harness_neutral | 38.4 | 0 | 1.8 (2) | 6.8 |
| wave_run_redbase | not run | - | 1.8 (1) |  |
| wave_liveness | 319.4 | 1 | 1.6 (3) |  |
| state | 66.3 | 0 | 1.5 (1) | 24.9 |
| session_summary | 68.7 | 0 | 1.4 (1) |  |
| team_gate_paths | 105.1 | 0 | 1.3 (2) |  |
| tags_audit | 26.6 | 0 | 1.1 (1) |  |
| rounds | 26.3 | 0 | 1.1 (3) |  |
| agent_guide | 1.0 | 0 | 1.1 (1) |  |
| stages | 19.4 | 0 | 1.0 (3) |  |
| spawn_cleanup | 24.2 | 0 | 1.0 (2) | 4.3 |
| text_files | 30.1 | 0 | 1.0 (1) |  |
| config | 190.8 | 0 | 0.9 (3) |  |
| single_writer | 9.2 | 0 | 0.8 (2) |  |
| gitattributes | 32.7 | 0 | 0.7 (2) |  |
| spawn | 42.8 | 0 | 0.7 (1) |  |
| model | 8.6 | 0 | 0.7 (2) |  |
| wave_facts | 56.0 | 0 | 0.7 (1) |  |
| gh | 24.7 | 0 | 0.6 (1) |  |
| entry | 82.6 | 0 | 0.6 (1) | 3.0 |
| tags_label | 87.6 | 0 | 0.6 (3) |  |
| fwx_dir | 2.7 | 0 | 0.4 (3) |  |
| cli | 22.2 | 0 | 0.3 (3) |  |
| tags | 9.8 | 0 | 0.2 (2) |  |
| tags_sync | 59.1 | 0 | 0.2 (1) |  |
| worker_settings_link | not run | - | 0.1 (1) | 2.7 |
| cost_workers | 3.9 | 0 | 0.1 (3) |  |
| cost_orchestrator | 3.5 | 0 | 0.1 (2) |  |
| guard_stray_mode | 4.2 | 0 | 0.1 (1) |  |
| trusted | 1.5 | 0 | 0.1 (2) |  |
| progress_encoding | 0.4 | 0 | 0.1 (1) |  |
| record | 0.3 | 0 | 0.1 (2) |  |
| evidence | 1.5 | 0 | 0.0 (2) |  |
| workflows | not run | - | 0.0 (2) |  |
| state_crlf | 0.6 | 0 | 0.0 (3) |  |
| cost | 1.5 | 0 | 0.0 (1) |  |
| skill_descriptions | 0.9 | 0 | 0.0 (3) |  |

CI seconds per shard: 225, 321, 233. Shard 2 decides the wall time.

## DTC-422: FIX, test defect

- **Cause.** `tests/test_verify.py:486` asserts `not os.path.isdir("/tmp") or private.startswith("/tmp/")`. On Windows `/tmp` is `C:\tmp`. The engine rightly puts the
  folder in the user's Temp (`lib/fwx/core/verify.py:89-100`), so the test fails on any Windows machine that has a `C:\tmp`.
- **Why it "passed earlier the same day".** `C:\tmp` on this machine was created on 2026-12-18 at 23:28, the day of the issue. It holds 49 `forge-test-*` folders:
  forge's test runner uses `/tmp` whenever it exists (`forge:forge/tmpscope.py`, `base`).
- **Proof.** A probe of the same call printed: made `...\Temp\fwx-check-vqhlw88u`, gone `True`, name right `True`, `isdir(/tmp)` `True`, `startswith(/tmp/)` `False`.
  The folder **is** removed; the FAIL line was misread. Ten older `fwx-check-*` folders (2026-12-06 to 12-16) are in Temp, nine of them empty. Where they came from is
  not known.
- **Change.** Line 486: `(helpers.WINDOWS or private.startswith("/tmp/"))`. Line 493: `dir=None if helpers.WINDOWS else "/tmp"`. The failing test is already there (it
  needs a `C:\tmp`). The changed test was not run.

## DTC-426: FIX, delete the redundant check

- **Reproduced** with the two-subphase fixture of `tests/test_plan.py`. `01.2-b` with `part: 2`: its own folder says `tasks[S2].part: 2 is above size.parts 1`. With
  `part: 1`: the phase folder says `part: 1, but the phase's task T2 is part 2`. With `size.parts: 2`: its own folder asks for a subphase on every task. forge's v2/14
  folders no longer exist.
- **Who reads a task's `part`?** Only the lint (`lib/fwx/plan.py:448-473`). The `part` in `execute/brief.py` is the folder's name, another thing.
- **Change.** Delete `plan.py:447-449` ("above size.parts"). A phase with several parts is still held by `subphase` and by lines 469-473. Lost: a wrong number in a
  one-part phase, which nothing reads. Correct the module's docstring too (lines 10-11).
- **Proof.** With the lines gone, `01.2-b` alone loses that error, and the phase folder still refuses a wrong part number.
- **Test first.** In `tests/test_plan.py`: `check_phase` on `01.2-b` alone, `part: 2`, has no `part` error (red today with the message above). Remove the cases at lines
  250 and 323, which pin the deleted check.

## DTC-432: FIX, all six points hold

**`fwx test`: delete it.** fwx is installed in other people's projects, where a command that runs fwx's own suite has no use, and CI and `project.checks` already loop over
the files. Delete `OLD_EXTRA` and its branch (`lib/fwx/routes.py:92-93, 142-145`); `fwx test` then answers `unknown command: test`, exit 2, like any other wrong word. Put
the loop in CONTRIBUTING.md, step 3: `for t in tests/test_*.py; do python3 "$t" || [ $? -eq 77 ] || echo "FAILED $t"; done`. Test first, in `tests/test_cli.py`:
`fwx test` exits 2 and its output names no `forge`. Today it says `now 'forge test fwx'`, and that command answers "fwx's suite lives in fwx's own repository, run it
there" (both ran, both exit 2).

| Where | Wrong | Right |
|---|---|---|
| `docs/agent-guide.md:11` | rows `fwx ignore`, `fwx fields`, `fwx tags` | `framework ignore`, `framework fields`, `framework tags` (`forge:forge/cli.py:1895-1899`) |
| `docs/agent-guide.md:30` | run in parallel by the setup tool's runner | run one by one, or all with the loop in CONTRIBUTING.md |
| `docs/agent-guide.md:69` | `forge commit` runs the naming rule and refuses a bad path | no command runs it; `python3 -m fwx.layout` checks a tree by hand |
| `docs/agent-guide.md:95, 198` | the `framework` section of forge's configuration | `plugin_settings.fwx` of `config/forge.json` (`forge:forge/plugins.py`, `_table`: `framework` is read only as the old place) |
| `docs/agent-guide.md:197` | `config/projects/<name>.json` | `config/projects/<name>.claude.json` |
| `docs/agent-guide.md:241-244` | the shared file sets `framework`; a shared `framework: true` fills `LINEAR_API_KEY` and brings the permission rules | the field is `plugins`: listing `fwx` does that, on a machine where the plugin is installed; `framework: true` is refused (`forge:forge/lib.py:463-470, 633`) |
| `docs/agent-guide.md:485` | `fwx test` is refused with `'forge test fwx'` | delete the clause |
| `lib/fwx/config.py:241, 244` | `config/forge.json framework.models` | `config/forge.json plugin_settings.fwx.models` (`tests/test_config.py:190-192` pins the old text: change it first) |
| `lib/fwx/config.py:224` | the schema in README.md | the schema in docs/agent-guide.md, section 3 |
| `lib/fwx/execute/close.py:32` | the naming rule of `forge commit` | the naming rule of `lib/fwx/layout.py` |
| `data/tags.default.json:3` | copied by `forge new --framework` | copied by `forge guard` (`forge new` now makes a session profile) |
| `lib/fwx/core/arm.py:36` | `.github/scripts/review_gate.py` | `gate/review_gate.py` |

Stale in comments and credits only: `NOTICE:24-25, 32` (one repository with forge; forge runs the `fwx` job), `tests/helpers.py:7, 60, 83` (`forge test`),
`tests/wave_run_world.py:2` (`scripts/bench/wave_cost.py`), `lib/fwx/commands/state.py:242` (names forge's test as if it were here). Checked and right:
`forge sync --apply NAME` and `--all`, `forge plugin add`, `forge project add`, `forge toolchain --fix`.

**Found on the way: `lib/fwx/layout.py` (136 lines) has no caller.** Only `test_state_cli` and `test_close_record` import it, and `fwx docs commit` does not run it. Delete it
with those checks, or have `docs commit` call it. Deleting fits the philosophy, unless badly named files have been a problem since forge's `commit` went.

**README drawing (`README.md:10`), an owner question.** `docs/workflow-tree.svg` has "Gather context" but no wayfinder, heal or catch-up, and still draws the paused
factory. Redraw it, or drop the line.

## DTC-394: fix two, drop four

| Item | Verdict | Reason |
|---|---|---|
| `test_review_gate.py` | **FIX, before anything else here** | `gate/review_gate.py` (170 lines) decides merges in every guarded repository, and no test in fwx or forge runs it. fwx tests only the rules it imports (`test_record`, `test_tags`, `test_trusted`); forge's guard tests use a toy gate |
| `docs_files` equals forge's ignore block | FIX, small | if the two drift, documents are silently not committed. `forge:forge/gitblock.py:72` says fwx's suite ties them; it does not |
| `live_check.py` and its test | drop here | forge kept its own (`forge:scripts/dev/live_check.py`, with a toy fwx); real waves are fwx's live check |
| `wave_cost.py` | drop | it compares against `execute.js`, which is gone; `fwx wave cost` measures real phases |
| the walk's word check | drop | a banned-word list for a finished migration; the four files have no hit today |
| parity of the two `sysutil.py` | drop | they have parted: of 20 common names 8 are identical, and `spawn_group`, `kill_group` and `is_private`, all on the old parity list, now differ |

- **Gate test.** Take `712d94fb:tests/test_review_gate.py` from forge's history (696 lines). It already has a variant for fwx's layout (`gate`, `lib`; lines 68-69): keep that
  one, delete forge's, fix the paths. It must be seen failing through its own `--mutants` (a forged record, a stale head, a label that lowers). Not ported or run here.
- **Ignore block test.** In `tests/test_entry.py`, beside the `ui-walk` case (line 103): a tree with one file of each shape of forge's `COMMITTED` and `NOT_COMMITTED`
  (`forge:tests/test_framework_ignore_block.py:1403-1406`); `docs_files` returns exactly the first list.

## DTC-333: WON'T DO

`test_wave_review` takes 41.1 s in CI, in shard 3 (233 s). Shard 2 takes 321 s and decides the wall time, so even a run of 0 s would save nothing to whoever waits, and at
most 41 runner seconds. The real saving was not measured: the in-process variant did not finish in 7 minutes on this machine. If CI time matters, dealing the files to the
shards by weight would bring the longest from 321 s towards the mean, 260 s, with no change to a test.

## DTC-328: ALREADY SOLVED

The issue exists because fwx fell back to the full local suites when CI gave no answer. `5eb6d77` (DTC-324, forge PR 418) removed that: "With CI it never lets the local gate
stand in" (`lib/fwx/core/ci_gate.py:10`, and line 26). `local_fallback`, the setting it wanted to extend, is in neither repository. CI runs all 73 files on Linux in about
6 minutes. A `--wsl` command would be forge code for a case that no longer happens.

## DTC-302, item by item

| # | Repository | Still true? | Verdict |
|---|---|---|---|
| 1 | forge | yes: `forge:forge/guard.py:456` adds `Review gate` with no source, while line 461 gives `All checks` its `integration_id`; fwx's live ruleset shows the same | **the owner decides.** One line would pin it to GitHub Actions (`github-actions[bot]` posts it today). That should stop a status posted with a person's login, which agents hold, but not one from a pull request's own workflow. Recommended; not tried |
| 2 | fwx | yes: `_label` in `lib/fwx/commands/tags.py` reads the base's catalogue | WON'T DO: labels only raise, and `arm` reads the default branch's catalogue itself |
| 3 | fwx | yes: `lib/fwx/routes.py:59` shows `[--base REF]` and `_arm` ignores it | **FIX**: take it out of the help and refuse it. Test first: `fwx tags arm --pr 1 --base x` exits 2 |
| 4 | forge | yes: `forge guard ""` listed every guarded repository (ran, a dry-run) | WON'T DO: `--apply` with an empty name is refused (`forge:forge/cli.py:2235`) |
| 5 | fwx | yes: `lib/fwx/core/arm.py:47-51` gets the local recipe | WON'T DO: where no recipe is committed the gate reads none, so `arm` is the stricter of the two |
| 6 | forge | yes: the fake `contents` PUT in `forge:tests/test_pr_guard.py:209` ignores `sha` | WON'T DO: GitHub itself refuses a stale blob, so the cost is a failed dry step, not a wrong write |
| 7 | forge | yes in code: `forge:forge/guard.py:95`, `shutil.which("gh")`; not reproduced | WON'T DO: whoever can put a `gh.exe` in the checkout can already change what runs there |
| 8 | forge | in part: `_guard_pr_problems` in `forge:forge/cli.py` now also compares the repository the caller names, not the whole file | WON'T DO: an edit to the caller is critical and waits for the owner |

## Order

1. The gate's test (DTC-394).
2. DTC-426, DTC-422 and the liveness test, a few lines each.
3. DTC-432 with DTC-302 (3): the wording and the two dead options, one pull request.
