# Status: 04-simpler-code
Closed: 2026-12-29
36 pull requests in seven areas: 595 lines fewer in the engine, waiting and CI faster, the real faults repaired; `report.md` says what was found, and #134 holds what is left.
Pull requests: 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 106, 107, 108, 109, 110, 111, 121, 122, 123, 124, 125, 126, 127, 128, 130, 131, 133

## Now
Nothing. What was not done stands in #134.

## Done
- The order of the areas, in `plan.md`; the map of the code, in `research/context-map.md`, and its history, in `research/context-history.md`.
- 86, merged 2026-12-28: a review by Gemini 4 Carbon counts at the gate. The light Gemini models keep counting as a seat, by the owner's word.
- 88, merged 2026-12-28: git is asked once per command where the repository is. Process starts of `apex session --json` 24 to 8, of `apex wave list` 17 to 3; `apex discuss --json` takes 0.52 s instead of 1.06 s.
- 87, merged 2026-12-28: Gemini 4 Neon reads, Gemini Helium is the light helper, Gemini 4 Carbon is refused.
- 89, merged 2026-12-28: a waiting command asks Orca only what can still change, up to 1,800 program starts an hour fewer beside a run.
- 90, merged 2026-12-28: an Orca fault that passes pauses a run, whichever call meets it.
- 92, merged 2026-12-28: which model takes which seat is a setting; the review record reads the maker and the model from the id, so a new model needs no change here.
- 93, merged 2026-12-28: a worker's finished report names the branch the run made for it.
- 91, merged 2026-12-28: a folder name in `.apex/` starts with a letter or a digit and holds letters, digits, dots, hyphens and underscores.
- 94, merged 2026-12-28: four parts nobody used are gone, 262 lines fewer. A new user writes one settings file, not two.
- 95, merged 2026-12-28: the worktree setup runs a command the way a check is run, 355 lines fewer.
- 96, merged 2026-12-29: `apex wave revert` and `--revert` are gone, 285 lines fewer.
- 97, merged 2026-12-29: the wave commands know one way to run, 316 lines fewer.
- 99, merged 2026-12-29: a phase whose work was finished outside Apex's steps can be closed, with a reason and at the owner's word; the last four leftovers of the factory are gone.
- 98, merged 2026-12-29: repairs of the walk and of the sidebar's data; a browser that a stop could not end is remembered and found again.
- 100, merged 2026-12-29: with no answer from Orca a run pauses and can be resumed, by one rule; whether a relaunched run lives is read from a lock it holds. 30 lines fewer in the engine.
- 101, merged 2026-12-29: `apex docs commit` saves every file git tracks already, also a removed one, and asks origin 3 times instead of 7.
- 102, merged 2026-12-29: what a wave leaves is judged by what is true: the briefs of a close, the facts of a part, the cost, the replies.
- 107, merged 2026-12-29: the sidebar shows all parts of a closed phase as done, by the owner's word.
- 104, merged 2026-12-29: a run ends a question, a worker and a worktree cleanly, also when a removal is cut; two loose tests repaired.
- 109, merged 2026-12-29: in the sidebar a part in review is the current one, and a cancelled phase says so and carries no mark, by the owner's word.
- 103, merged 2026-12-29 by the owner's yes: CI runs once per commit and each runner takes two test files side by side: 3 min 48 s instead of 7 min 24 s, the same 73 files.
- 106, merged 2026-12-29: repairs in the commands around the review gate; `apex pr wait` no longer ends on an old run's result while a newer one is going.
- 108, merged 2026-12-29: the state layer and the settings, 71 lines fewer in the engine; two sessions no longer make two phases of one number.
- 110, merged 2026-12-29: in the sidebar a closed phase in view has its check, and an old run of a cancelled phase asks for nobody.
- 121, merged 2026-12-29: the check of a plan says each rule once and judges a part as the run does; its main test takes 10 s instead of 85 on Windows.
- 123, merged 2026-12-29: one test case for each rule of the settings and the state, 245 lines fewer; the team test takes 16 s instead of 52 on Windows.
- 122, merged 2026-12-29: judging what a wave leaves takes 86 lines fewer; the review of a critical part starts git 23 times instead of 49; a later part no longer makes an earlier one's gate look failed.
- 124, merged 2026-12-29: the agent texts say what holds today; closing a phase is numbered steps with a table of exits, a third shorter; one rule for what may be published.
- 125, merged 2026-12-29: repairs of a run, its removal and its closing review: a worker that only pauses is not taken as failed at once, and a removal and a resume no longer write over each other.
- 126, merged 2026-12-29: the stop before a run shows what the owner has to do first (#116), and an agent is told each thing once (#114): a reviewer's brief is 116 words instead of 260.
- 127, merged 2026-12-29: the gate on CI is written once; a cancelled run that a later one replaced no longer holds a commit, and `apex pr wait` waits for the check itself, not for one of the same name.
- 128, merged 2026-12-29: preparing a run asks git less (17 times instead of 77 when a run starts again from its gate); one rule says which phase a part belongs to and which post-mortem counts.
- 111, merged 2026-12-29 by the owner's yes: the review gate counts what a project protects and says what it owes in full; only a real review record counts as one.
- 130, merged 2026-12-29 by the owner's yes: one rule for the globs of the catalogues and the settings; a change of the guide for agents has one reviewer.
- 131, merged 2026-12-29: one reader of the runs on disk, 62 lines fewer in the engine; the facts of a part start 9 programs in place of 49 beside 40 runs; `apex wave list --phase` shows the runs of one phase.
- 133, merged 2026-12-29: a read of GitHub survives a network drop of half a minute, a longer one pauses the run, and a worker whose session is gone is noticed at once (#112, #113).

## Blocked
Nothing.
