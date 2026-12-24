# Status: 01-security-and-followups

## Now
- The gate's pin at e6be50ec, critical, one pull request in each repository that calls the gate (579 in plasma). Sonnet found nothing; one Gemini session reads all of them. Then the records, the message, the owner's yes.
- Last piece: small follow-ups of the checks before a push, in plasma and apex.

## Resume here
1. Gemini's reports on the pins, the three records at the heads, the message to the coordinator.
2. The follow-ups: an executor, reviews, the records.
3. `worker_done`.

No Gemini without the coordinator's word. Each merged worktree goes with `orca worktree rm`, one by one, after a look at `git status` and at commits that are not on origin, then its local and remote branch.

## Done
Merged on 2026-12-24:
- 51, work 1: apex's own critical paths hold in every repository, and the public review record holds no finding's text.
- 53, work 2: one reader of the default branch, and small corrections of the commands.
- 54 and plasma 563, work 4: a CI run for each push to the default branch, and the gate's pin in plasma. The pin in stack too.
- 50 and plasma 572, work 3: a team keeps its documents on `apex-docs` beside a protected default branch, a new team from the start.
- 57: a project without a team may do the same, and a hook's refusal is told whole.
- plasma 570: a push to `apex-docs` is scanned for secrets.
- 60 and 65: a finished heal is closed with one line and listed; a heal can be the first thing in a project; no second `.apex/` where the shared one could not be fetched.
- 62, work 5: what apex says about a cut, a failed or an ended run is true.
- 64: a lock file or a package manager's settings file always counts as an edit of what the checks trust.
- plasma 567: plasma's documents left the default branch; those of plasma and apex are public on `apex-docs`.

## Answered without a change
- `project.factory_branch` stays: a skill reads it. The roles `orchestrator` and `runner` stay in `models`: taking them out would stop files that name them from loading.
- The row that `apex verify` writes in `audit.tsv` enters a pull request only where the documents are on a phase's branch. With the documents on `apex-docs` it no longer does. Giving the file a low level is no answer: apex trusts its rows.
- Issues 46 and 47 are with the heal `03-waiting-workers`.
- The picture `docs/workflow-tree.svg` shows a review per part; there is one at the end. A picture is the owner's.

## Blocked
Nothing.
