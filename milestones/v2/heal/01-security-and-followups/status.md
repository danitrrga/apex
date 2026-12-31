# Status: 01-security-and-followups
Closed: 2026-12-24
The security fixes and the follow-ups of this heal are merged, in apex and in plasma; the list is under Done.
Pull requests: 50, 51, 53, 54, 57, 60, 62, 64, 65, 68, danitrrga/plasma#563, danitrrga/plasma#567, danitrrga/plasma#570, danitrrga/plasma#572, danitrrga/plasma#579, danitrrga/plasma#580

## Now
Nothing: the heal is closed.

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
- plasma 579: the gate's pin at e6be50ec, in each repository that calls the gate.
- 68: the lists of a project are lists, or null for none; any other value is refused with one line.
- plasma 580: the text checks read UTF-16, and `ci-local` runs the same secrets scan as `pre-push`.

## Answered without a change
- `project.factory_branch` stays: a skill reads it. The roles `orchestrator` and `runner` stay in `models`: taking them out would stop files that name them from loading.
- The row that `apex verify` writes in `audit.tsv` enters a pull request only where the documents are on a phase's branch. With the documents on `apex-docs` it no longer does. Giving the file a low level is no answer: apex trusts its rows.
- Issues 46 and 47 are with the heal `03-waiting-workers`.
- The picture `docs/workflow-tree.svg` shows a review per part; there is one at the end. A picture is the owner's.

## Blocked
Nothing.
