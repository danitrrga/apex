<!-- referent: pstack plugins/pstack/skills/poteto-mode/playbooks/opening-a-pr.md @36885ea, shipping.md @36885ea and worktree-cleanup.md @36885ea -->
<!-- copied-from: mattpocock/skills skills/engineering/domain-modeling/SKILL.md @49dd158 (lines 70-72, the three tests of an ADR, word for word; step 2 turns the list into one sentence and adds the rest) -->

# Closing a phase

Do these five steps in order, after the last part's review. `<branch>` is the phase branch; `<default>` is `project.default_branch` of `.claude/apex.json`, else what `origin/HEAD` names, else `main` or `master`. When `part_repos` of `apex session --json` is not null, do step 1 once per distinct repository of its entries, from its `worktree`, with its own `default_branch` and `origin`; each gets its pull request before any body names another.

1. **Land.**

**a. Before any push, whatever the origin.**
- Stop the agents you launched that work in the phase worktree.
- Take a one-use file of an agent (a scratch script, a log) out of the diff.
- Look for a secret in every commit the push sends: `git log -p --cc origin/<default>..<branch>` (`<default>..<branch>` with no `origin`). A hit stops the close, pushed or not: tell the owner commit, file and line, never the value; push nothing more and rewrite no history. On a pushed branch the key is changed first.
- Never push to `<default>` or to a branch in `production.branches`: a merge there ships without the owner's review. A deploy goes only through the consent window; a "no" is reported once, not retried. A push that fails: give git's message and stop, never force.

**b. Close, by `origin`.** On every origin, by the close's exit:

| Exit of the close | Do |
|---|---|
| 0 | c, d; on GitHub then e |
| 1, its line says `push the branch, then run the close again` | look as in a at the new commits, push, run the same command |
| 1 otherwise | c, d, tell the owner the line, stop. A record that cannot pass without the owner is told in the chat |
| 3 | c, d, tell the owner the line, stop |
| 2 | c if a closing run started, tell the owner the line, stop |

After a stop: no commit, push, merge command or later step.

On GitHub:
1. `git push origin <branch>` from the worktree.
2. The pull request. Write its title (line 1) and one line of body to a new scratch file, checked as `Issues` 4 of `SKILL.md` says. The CI gate may have opened a draft (`gh pr list --head <branch> --state open --json number,isDraft,isCrossRepository`; take only one whose `isCrossRepository` is false): `gh pr edit <number> --title "$(head -n 1 <file>)"`, then `gh pr ready <number>`. None: `tail -n +2 <file> | gh pr create --base <default> --title "$(head -n 1 <file>)" --body-file -`.
3. With `run_in_background`: `apex wave close --phase <phase folder> --pr <number> --orchestrator "orca_session_id:$ORCA_AGENT_SESSION_ID"` (no flag when the variable is unset). It mails this chat once, `<nr> is reviewed`, `the review of <nr> failed` or `the review of <nr> needs you` (the close's last line is the text), and arms the pull request itself; you merge nothing by hand.

An `origin` that is not GitHub:
1. `apex wave close --phase <phase folder>` as above, with no `--pr`.
2. Write the body (d) to a new file, `git commit --allow-empty -F <file>` with the trailers the branch's other commits have, then `git push origin <branch>`. No `gh`.
3. Give the owner the merge command into `<default>` as one line to paste; do not run it.

No `origin`: the same without the push.

**c. After the close ended**, in this order:
1. Look as in a at the commits its run added. A hit: with a pull request, `gh pr ready <number> --undo`; then as in a.
2. When the close command has ended, whatever its exit, tell the owner in the chat, whole (the place, what is wrong, the fix), each security finding its closing run did not fix, whichever seat raised it: `findings.consider`, `findings.note`, `findings.outside` and `outside` of `apex wave --run <R> --json` (`<R>` is the newest closing run `apex wave list --phase <phase folder>` shows), and those the run's last line names as open (`runs/<R>/*-findings.json` under `apex_dir` of `apex session --json`). A `low` parcel has no closing run.
3. Apply `Issues` of `SKILL.md` to `outside` and `findings.outside` (the large items) of the same JSON.

**d. The body** is `$(apex path templates/phase/report.md)`, filled once for the phase as `part-report.md` fills it for a part: `apex wave --part-dir <part folder> --facts` for each part in order (with no subphases the part folder is the phase folder), and the closing run from the JSON of c. Its first line is the last `Parcel:` line the close printed. Evidence is per part: commit, command, exit code; facts that exit 2 are `no evidence row`, never guessed. Goal starts with the problem, not the diff; Done has a line per part; Outside adds `not_built` and `later` of `plan.md`; PR is `this pull request`, or the other repository's. Of a private finding it holds what `Issues` 6 allows. A closing commit's message is the body, checked as `Issues` 4 says. On GitHub, merged already or not: title on line 1 of a new file, body under it, checked the same way, then `tail -n +2 <file> | gh pr edit <number> --title "$(head -n 1 <file>)" --body-file -`.

**e. Wait** (GitHub, after exit 0). On the close's `merge: armed:` line, start `apex pr wait <number>` in the background, with no `gh` poll loop of your own. On a line with `until the gate has run again`, run `apex tags arm --pr <number>` once after step 5 and go by its line as here. On any other but `merged:`, tell the owner the line: the move is his.

The cards (Cards of `executing.md`): when `apex pr wait` ends with 3, or the arming says that the move is the owner's, `apex card merge <folder> --pr <number>`; for some seconds after the review record is posted it ends with 1, so ask for it again at the next turn that comes anyway. When `apex pr wait` ends with 0 and the pull request was of one part of a phase that goes on, `apex card merged <part> --pr <number>`.

| `apex pr wait` exit | Do |
|---|---|
| 124 | start it again |
| 3 | tell him the line |
| 1 | mend what its line names, look as in a, push, run the same `apex wave close` again and follow b from its exit; a closed pull request: tell him |
| 2 or 77 | say so (`apex pr status <number>` reads it once) |

Steps 2 to 5 go on meanwhile, merged or not.

2. **Record.** Read `## Decisions` of the phase's `context.md`. A line goes to the durable record only when all three are true: (1) **Hard to reverse**: the cost of changing your mind later is meaningful; (2) **Surprising without context**: a future reader will wonder "why did they do it this way?"; (3) **The result of a real trade-off**: there were genuine alternatives and you picked one for specific reasons. Otherwise it stays in `context.md`. A line that passes goes to `.apex/adr/NNNN-slug.md` (next number, from `0001`): a title, one to three sentences with the context, the decision and why, in the line's words, and `Rejected:` only when the owner's is worth remembering. When none passes, say so in one line.
3. **Stage.** A phase folder not in `phase-review` (`apex phase list --json`) means a missed step: go back to `phase-review.md`. `apex stage <phase folder> closed --why-file -` with on stdin `PR <url>` (`gh pr view <number> --json url` in that repository's worktree; several repositories: space-separated) or, with no pull request, `commit <sha>` of the closing commit, then the `filed:` and `private:` entries of the closing run (their form is in `executing.md`). Commit `.apex/` (Commits of `.apex/` in `SKILL.md`).
4. **Cleanup.** In this order:
- `apex walk stop --dir <phase folder>`, and once per subphase folder. Exit 1 (a session or app left): tell the owner the line.
- `apex wave remove --run <R>` for each run `apex wave list --phase <phase folder>` shows (the phase folder's and its subphases'); other runs are not yours. It refuses (exit 2) a run still alive: leave it.
- Each phase worktree stays: say so in one line with its path. `plasma prune` removes it once its pull request is merged, not you.
5. **Next.** With no open phase left in the milestone (`apex phase list --json`), say in one line what could come next. Once the phase is closed and its last pull request merged, or there is none, show `apex card finished <phase folder>`.
