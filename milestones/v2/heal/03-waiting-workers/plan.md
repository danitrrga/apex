# Heal: 03-waiting-workers

## Purpose
A worker that stands still must never wait for nobody. A question from a worker that `apex agent start` made reaches no one (issue 47), and `apex agent wait` calls a worker failed when Orca only asks for a fresh read (issue 46). Beside them, a failed start can leave a session in the worktree the next worker gets (issue 55), and the reviews of pull requests 49 and 56 left eight small things (issue 58). The owner asked on 2026-12-23 to go over the open issues and advance as much as possible, and to keep it simple: "don't over-engineer everything".

## Extent
- In: issues 46, 47, 55 and 58 of this repository, each fixed in a ready pull request or answered with evidence.
- Out: the documents branch and its commands, issue 48, the gate, the sidebar, any command beyond the answer.
- If it grows past this, stop and say so.

## Work
1. **Pull request A** (issues 47 and 46): `apex agent wait` returns with exit 3 when the worker asks, prints the question; `apex agent answer` gives the answer; a `source_changed` is read again without the old cursor.
2. **Pull request B** (issues 55 and 58): a failed start that says something stayed open counts as unclear, as `outcome_unknown` does; the two cases of `tests/test_wave_run_steer.py` that failed once are looked into. Of 58 nothing else, unless the work shows a person or an agent would meet it.
3. One small worker on the real Orca asks one question, and gets its answer through what A prints.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- One small command, `apex agent answer`, is part of the fix. Tried on the real Orca on 2026-12-24: `send --to dispatch:<id>` is refused when the session that asks is itself a worker, while a reply from the terminal that started the worker reaches it from any session.
- Exit 3, since `apex wave run` already uses 3 for "someone has to look".
- `wait` only looks at the question and never takes it from the mailbox. Taken, Orca tells the worker at once that its coordinator stopped and that it must decide alone (seen in the same trial). The answer is what clears it.
