# Status: 01-security-and-followups

## Now
- 64 in apex, critical: what the gate counts as an edit of what the checks trust. Head 0aac288: reviewed by Gemini and Sonnet, record valid, green. Waits for the owner's yes.
- 567 in plasma, critical: the default branch as it looks after the move. Head aa08417d: reviewed by Gemini and Sonnet, record valid. Waits for the owner's yes and for the publication of plasma's documents, which goes first.
- The documents of apex are published on `apex-docs`; those of plasma follow by the same steps. The installed apex and plasma are up to date.

## Resume here
1. After the merge of 64: the gate's pin in each repository that calls the gate, prepared together. A Sonnet review with the security lens, and one Gemini session for all of them when the coordinator says so.
2. After the merge of 567: its worktree and branch go.
3. When all is merged or answered: `worker_done`.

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

## Answered without a change
- `project.factory_branch` stays: a skill reads it. The roles `orchestrator` and `runner` stay in `models`: taking them out would stop files that name them from loading.
- The row that `apex verify` writes in `audit.tsv` enters a pull request only where the documents are on a phase's branch. With the documents on `apex-docs` it no longer does. Giving the file a low level is no answer: apex trusts its rows.
- Issues 46 and 47 are with the heal `03-waiting-workers`.
- The picture `docs/workflow-tree.svg` shows a review per part; there is one at the end. A picture is the owner's.

## Blocked
Nothing.
