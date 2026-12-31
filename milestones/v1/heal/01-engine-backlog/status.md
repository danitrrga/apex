# Status: 01-engine-backlog
Closed: 2026-12-22
Every open issue of its plan is fixed, closed with evidence or handed over.
Pull requests: 19, 20, 22, 25, 27, danitrrga/plasma#523

## Finished on 2026-12-22
Every open fwx issue of this heal is fixed in a merged pull request, closed with evidence, or handed over.

## Done
| Pull request | Issues |
|---|---|
| fwx 19 | DTC-337 |
| fwx 20 | DTC-364: the fix loop |
| fwx 22 | DTC-195, 299, 343, 376, 401, 423: questions, pauses and resumes of a wave run |
| fwx 25 | DTC-394, 422, 426, 432: `fwx docs commit` with several sessions, `fwx agent wait` closes its tab, small fixes |
| fwx 27 | DTC-439, 440: a close on a terminal that takes no output, a record against a stale file list |
| forge 523 | DTC-302 item 1: `Review gate` is accepted only from GitHub Actions |

- Closed with evidence and no change: DTC-305, 307, 308, 310, 328, 333, 334, 335, 338, 349, 365, 366, 367, 368, 377, 421. The reasons are in `research/`.
- `fwx agent wait` closed the right tab the first time it closed a real one (one case, Windows).

## Handed over
- The rest of DTC-302: another lane.
- The binding of forge 523 is applied to fwx only. The coordinator watches the first fwx pull request that does not wait for the owner; after it turned green, `forge guard --all --apply` binds the other repositories. If it stays blocked, the source of the check goes back to "any source" in fwx's ruleset settings.
- The verdicts on DTC-58, 129, 151, 184, 203 and 425: replaced by the list the owner approved on 2026-12-22.

## Not proven
- That GitHub refuses `Review gate` from another source, and that a green one merges with the binding.
- The refusal of `fwx tags record --post` on a real stacked pull request: tested with the toy gh only.
- A whole `fwx wave run` interrupted and resumed on the real Orca: one real worker was tried, not a run.
