# Status: 03-waiting-workers
Closed: 2026-12-24
A worker that asks is answered with `apex agent wait` and `apex agent answer`, and a failed start that leaves a session open gets no neighbour; issues 46, 47, 55 and 58 are closed.
Pull requests: 61, 63

## Now
Finished. No worktree or branch of this heal is left.

## Done
- Pull request 61, merged: issues 47 and 46. Tried on the real Orca: a question and an escalation, from two workers of one terminal, each answered and finished.
- Pull request 63, merged: issue 55 and item 8 of issue 58. The run takes back and releases the failed worker by itself; it pauses only when Orca does not name that worker. The first version always paused, which would have cost the owner a resume for a fault nobody had seen.
- Issue 58: the other seven items stay as they are, each with its reason in a comment there.

## Watch
- The failed start was tried only with the toy Orca: no recent run held one.
- A reviewer whose start fails twice this way ends the run without Orca's reason in the last line; the progress note has it.

## Blocked
Nothing.
