# Status: 01-orca-sidebar

Finished on 2026-12-23, outside the steps of Apex: the sidebar is live, merged as pull request 18 of danitrrga/apex, with its code in `orca/` and `orca-ui/`. The owner agreed on 2026-12-29 to close the phase. `apex phase list` still shows it as open, since the stage table has no way from `discuss` to `closed`. What follows is how it stood on 2026-12-22.

Stopped at a clean point on 2026-12-22 (usage limit, resets 02:10). No worker, wave or review is running.

- Code: branch `fwx/v1-01-orca-sidebar`, worktree `v1-01-orca-sidebar`, commit `0abf2fe`, clean, 6 commits ahead of origin, **not pushed**. PR 18 still shows the old head `426f814`.
- Look: thin Rail, three views (Wave, Plan, PRs). The decision is in `context.md`. Checked: plugin tests 30 of 30, agent guide 40 checks, both type checks, fresh bundle, 24 driven checks at 299 px. `tests/test_panel.py` last passed before this commit, which does not touch `panel.py`.

## Waiting for the owner

1. Is thin Rail the right direction, and what would he change? (`npm run preview` in `orca-ui/`, then serve `dist/gallery.html`.)
2. May the two font files (Geist, Geist Mono, OFL) be published? Until he says yes: no push, no fonts, no review of PR 18.

## Next step

Without his answers, only this: in `lib/fwx/commands/panel.py`, `_activity` cuts at 40 rows and so can drop the oldest stage rows, which the Plan's time bars need. Keep every stage row, test first in `tests/test_panel.py` (it takes over 80 s: run it in the background).

After both answers:

1. Apply his changes, rebuild, run the checks above.
2. If yes to the fonts: a forge PR adds their sha256 to `PUBLIC_ASSETS` in `forge/publish.py`. If no: drop the files and use the system font.
3. `forge lint` on the range from the installed checkout, push, and rewrite the PR 18 description.
4. One reviewer on Sonnet reads the final head (severity medium); post the record. The owner merges.
5. Linear issues: F7 (CI job for the UI check), F12 (duplicated run reader), a button from a stopped run to its orchestrator's chat, a "just merged" line.
6. Clean up: `orca plugin dev unload`, the prototype worktree `sidebar-prototype-gemini`, the preview server on 4319, the temp folders.
