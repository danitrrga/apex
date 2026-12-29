# Status: 04-simpler-code

## Now
Stopped at a clean point on 2026-12-29 for a restart of the computer. Nothing runs.
- `fix/walk-and-panel`: six repairs of the walk and of the sidebar's data are committed and pushed. Left: its last test run, then the pull request and its reviews.
- `refactor/last-factory-leftovers`: two of its five points are committed and pushed, the third is half done. With it comes the owner's yes of 2026-12-29: a phase whose work was finished outside Apex's steps can be closed, with a reason.
- Areas 1 to 6 are read and sorted. What is left of their repairs is joined into about twelve pull requests, by the files they touch.
- Next, in this order: these two, the faults of a run, the faults in judging a wave, the commands around the gate, the rest of areas 1 to 6, areas 7 and 8, then the three improvements (see `plan.md`).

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

## Blocked
Nothing.
