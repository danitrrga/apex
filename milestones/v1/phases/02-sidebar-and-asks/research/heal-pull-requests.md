# The pull requests of the heals

Draft of 2026-12-31, read only. Each number stands in the `status.md` of its heal as merged work, or has the branch name of a part of it, and GitHub says that it is merged. The owner said yes to writing them down once (item 74, e1597). It is done while this phase is built.

| Heal | Pull requests | How many | Where it stands |
|---|---|---|---|
| plasma v2/01, `01-engine-backlog` | 512, 513, 514, 515, 516, 517, 518, 533, 534, 536; in Apex: 24, 26, 28 | 13 | Done, and the line under `Closed:` for 536 |
| plasma v2/02, `02-marshal-v2-adoptions` | none proved | 0 | see below |
| plasma v2/03, `03-issue-fixes` | 544, 547, 549 | 3 | Now and Done |
| plasma v2/04, `04-cache-tax-asks` | none proved | 0 | see below |
| plasma v2/05, `05-new-user-faults` | 554, 555, 557, 562, 564, 565, 566, 568, 569, 573, 574, 576 | 12 | Now and Done |
| plasma v2/06, `06-repair-docs-faults` | 585, 586, 587, 598; in Apex: 71 | 5 | Now and Done |
| plasma v2/07, `07-simplify-past-work` | 611, 612, 613, 614, 615, 616, 617, 618, 621, 623, 624, 625, 626, 627, 628, 629, 633, 634, 635, 636, 639, 642, 643 | 23 | the name of the branch, and Done |
| plasma v2/08, `08-sensitive-files` | 608, 609, 610 | 3 | the line under the title, and Done |
| plasma v2/09, `09-apex-for-bots` | 619 | 1 | the line under `Closed:` |
| apex v1/01, `01-engine-backlog` | 19, 20, 22, 25, 27; in Plasma: 523 | 6 | Done |
| apex v1/02, `02-gate-and-security` | 41, 42, 43, 44; in Plasma: 545, 551 | 6 | Done |
| apex v1/03, `03-apex-runs` | 45, 49, 56 | 3 | Now and Done |
| apex v2/01, `01-security-and-followups` | 50, 51, 53, 54, 57, 60, 62, 64, 65, 68; in Plasma: 563, 567, 570, 572, 579, 580 | 16 | Done |
| apex v2/02, `02-project-documents` | 59 | 1 | the line under `Closed:` |
| apex v2/03, `03-waiting-workers` | 61, 63 | 2 | Done |
| apex v2/04, `04-simpler-code` | 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 106, 107, 108, 109, 110, 111, 121, 122, 123, 124, 125, 126, 127, 128, 130, 131, 133 | 36 | Done |

130 pull requests in 14 of 16 heals. None stands in two heals. 13 of these heals are closed; plasma v2/08 is still open and writes its own line at its close.

## Left out

- **plasma v2/02:** its text names pull request 519 only as something to wait for.
- **plasma v2/04:** its work was merged in a repository that is not public, so it is not named here.
- **plasma v2/01, v2/08 and v2/09** also had pull requests in repositories that are not public. They are not counted.
- 535, in the text of plasma v2/01, is an issue.
- Older heals, whose folders are gone, still show in branch names and texts (`heal 04` to `heal 16`). The sidebar lists the folders that are there, so they do not come back.

## What this means

- The branch name alone finds one heal of 16. `status.md` holds the rest, as sentences in many forms, which a program should not guess from.
- Proposed form, one line directly under the text of `Closed:`: `Pull requests: 554, 555, danitrrga/apex#71`. The reader takes only this line and the branch name, and shows a pull request once.
- Every heal here goes back to December 2026, so the list is written once, into the `status.md` of the 13 closed heals, and later heals write the line at their close.
