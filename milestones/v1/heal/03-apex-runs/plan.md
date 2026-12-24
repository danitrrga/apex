# Heal: 03-apex-runs

## Purpose
A run of apex that is cut while it starts a worker cannot be resumed, and its finished reviews are done again (issue 36). Beside it stand five small leftovers of an earlier review (issue 35) and seven comments that name a folder that never existed (issue 39). The owner asked on 2026-12-23 to go over the open issues and advance as much as possible, and to keep it simple: "don't over-engineer everything".

## Extent
- In: issues 35, 36, 39 and 52 (added on 2026-12-24 by the coordinator) of this repository, and one private issue on `wave report`, each fixed in a ready pull request or answered with evidence.
- Out: the gate and the close (`lib/apex/core/record.py`, `gate/`, `lib/apex/execute/close.py`, `bin/`: another heal has them), the sidebar, new features.
- If it grows past this, stop and say so.

## Work
1. **Engine pull request** (high: `lib/apex/execute/`).
   - A resumed run whose worktree is recorded with no worker asks Orca for the workers of its Orca run. One in that worktree: the run records it and waits for it. None: the worktree is removed and the worker starts in a new one. Orca gives no clear answer, or refuses the removal: the run ends as it does today.
   - An unreadable outside item is named with its task, so two of them never share an issue number.
   - The end of a run whose fix rounds are spent names the findings still open.
   - Added on 2026-12-23 at the coordinator's request, faults other heals met: the answer to a worker's question reaches the worker again (Orca takes only a UUID as the id of a repeated request), and `apex tags` without `--base` compares with origin's default branch.
   - A start that Orca does not answer pauses the run; the resume settles it. Before, the council's fallback could start a second worker in the same worktree.
2. **Texts and tests pull request** (medium: `skills/`, `tests/`).
   - `factory-issue` lists the open issues before it creates one, always.
   - Taking a job back works in a team project (`apex phase new SLUG --issue KEY`).
   - The two tests that pin sentences of a skill go.
   - The seven comments name the folder as it was.
3. **`apex wave remove` pull request** (high: `lib/apex/execute/`, issue 52, branch `fix/wave-remove-owner`).
   - A worktree belongs to a run only when the run's own files name it. The commit trailers no longer decide: after the merge every newer branch has them, so another's worktree could go.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- Issue 36 left two ways open. Asking Orca is taken, because it repairs the resume itself. The line that would say "the close ends with the process that started it" is not added: with a resume that works, a cut costs no review.
- A worker found alive is taken back, not stopped: a cut falls most often while Orca is starting it, and its work is good. No path ever starts a worker in a worktree that is already recorded, so two can never share one.
- The private issue needs no change: since commit `bcba3f1` every changed `package.json` is critical on purpose, for the gate, the tags and the wave review alike, so `wave report` agrees with them.
- The phase branch still starts from the local default branch. Asked and answered by the coordinator on 2026-12-23: it stays, and `git log origin/master..HEAD` is read before each push.
