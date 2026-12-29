# Heal: 04-simpler-code

## Purpose
Less code, simpler code, better and faster code, with the same behaviour. Owner (2026-12-28): "I would like to do some reviews of past PRs, trying to simplify and improve the quality of our code." Each change is measured against `philosophy.md` and `value.md` of plasma's durable documents: the minimum for the maximum, delete before simplifying.

Owner (2026-12-28, later): "let's keep the useful ones and the ones that are not being used. We can evaluate if they're needed and may help something and we can force their use. [...] We're not going to simplify for the sake of it. We're just going to simplify what's not needed and not aligned with the main intention of the whole software." So "nobody uses it" is a question and not a reason: why it was built, what it would give, why it is not used. Dead code nothing can reach, copies, and code whose purpose is gone still go. A factory comes later: where code changes anyway, the work goes in a function that a command of today and a factory could both call; nothing is built for it here.

## Extent
- In: the code, tests and agent texts of apex as they are today, read area by area with the merged pull requests that explain them. What slows a command, a run or the tests counts too, measured before and after.
- Out: new features, options and layers; a rewrite for taste; tests for their own sake; everything a person sees (the sidebar, the web page, the look of the docs), the architecture and the vision, where a finding is a proposal for the owner; the study of the agents of 2026-12-24; a rewrite in another language, for which this heal only collects facts.
- If it grows past this, stop and say so.

## Areas, in order
Lines are code without tests, on 2026-12-28; "changes" counts the commits of its largest file.

1. **The run of a wave** (`execute/run`, `relaunch`, `orca`, `spawn`, `commands/wave`, `commands/agent`; 3,600 lines): the largest file (1,911 lines, 132 changes), repaired by nine pull requests since it was built (15, 20, 22, 49, 56, 61, 62, 63, 66).
2. **What a wave leaves is judged** (`execute/integrate`, `report`, `review`, `brief`, `base`, `facts`, `close`, `cost`; 3,400 lines): the second largest (63 changes), repaired by 13, 14, 19, 20, 44, 64.
3. **The state, the settings and the documents** (`state`, `config`, `layout`, `docs_branch`, `core/stages`, and their commands; 3,000 lines): every command reads it at its start, and it grew by five pull requests in two days (50, 57, 60, 65, 68).
4. **The checkouts and the machine** (`execute/prepare`, `worktree_setup`, `cleanup`, `guard`, `sysutil`, `commands/worktree`; 2,300 lines): deletes folders and starts processes on three systems, so it is the riskiest per line.
5. **The plan, the sidebar's data and the walk** (`plan`, `plan_form`, `plan_step`, `commands/panel`, `walk`, `bin/apex`, `routes`; 2,900 lines): changed less often since it was built (2, 4, 18).
6. **The checks and the gate** (`core/`, `gate/`, `commands/tags`, `verify`, `pr`, the workflows; 3,600 lines): repaired often (26, 28, 42, 44, 51, 64), but most of it is critical and waits for the owner, so it comes after what can merge.
7. **The texts that steer agents** (`skills/`, `agents/`, `playbooks/`, `templates/`, `docs/agent-guide.md`; 2,500 lines): after the code, because they describe it.
8. **The sidebar and the web page** (`orca/`, `orca-ui/`, `apps/webpage/`; 6,600 lines): code only, with the look unchanged; the newest code and the least repaired.

The tests (33,000 lines, twice the code) are read with the area they pin.

## Work
1. Each area is read by three reviewers who do not see each other's answers: code, security, and what need not exist (`ponytail-audit`).
2. A verifier checks each finding in the code. One without a file, a line and a case is dropped.
3. What holds is repaired in small pull requests, one idea each, by at most two executors at a time in worktrees of their own. A missing test for a risky piece comes first, in its own commit.
4. Each pull request is read by a ponytail reviewer and, near its end, by one reviewer of a second model family, who gets every file it is about in full, the findings and the reason.
5. What the gate calls critical has a pull request of its own.

## Parts without a known user: what the owner decided (2026-12-28)
- Improved and used: what each review finds and what of it is worth a fix (`findings_cost`): repaired, counted for each reviewer, one line at the end of a phase. The list of runs for programs (`apex wave list --json`): one shared reader in place of three, an answer for one phase, used by the skills.
- Improved, then the old part goes: a worker and a reviewer check the form of their own report before they hand it in, and a side note in the wrong form no longer costs a review. The way back of a rejected report to the same worker goes once that check has proved itself in real runs; when it is built, this line says when that is judged.
- Taken out: `apex wave revert` and `--revert`; `layout.py`; three values of `apex session --json`, the text form of `apex discuss` and the demand for Claude Code's `worktree.baseRef`; the factory's options of the wave commands and its table of stages. The plans and the study of the factory stay; it is built fresh.
- The stop for the documents' former folder name stays until every machine has moved.

Owner (2026-12-29): the clean-up ends once the real faults are repaired. Not done, and in #134: what each review finds and costs, the check of one's own report, the shorter forms of the long agent texts, area 8.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- The size was the owner's word ("Treat this as a heal"), so no phase was made to size it.
- The reviewers read an area as it is on the default branch, not a diff; the old pull requests are only reasons.
- A finding about security is not described here or in a pull request: the text says only what the code does after the change.
- Which model takes which seat is read from the project's settings (`apex model <role> <size>`); each pull request has one review by a second model family near its end.
