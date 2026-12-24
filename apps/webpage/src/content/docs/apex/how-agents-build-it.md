---
title: How agents build it
description: What happens after you start building, how Apex runs builders in waves, merges their work, handles questions, and recovers from errors.
---

Start building in the agent's chat:

```text
/apex:execute
```

Apex starts one agent per task, each in its own folder. A program drives it rather than a model: it starts agents, joins work, runs tests, and counts tries. One go is a *run*. Building needs Orca, and you do not have to watch.

## Start and waves

Apex makes a branch and folder for the phase. Your folder stays on its branch, saving only Apex's documents there.

In the phase's folder, Apex runs the commands in your `worktree_setup` setting and checks that tests pass on untouched code (using GitHub's result when `ci.yml` is on GitHub). If tests fail, no builder starts.

Tasks run in waves; see [From idea to merge](/docs/from-idea-to-merge/). At most 3 builders run at once in one run; change this with your `limits` setting in [Settings](/docs/settings/).

## One agent, one task

Each builder gets its task, `context.md`, and `plan.md`, without the talk. For new behavior, it writes a test first, sees it fail, then writes the code. When a task only rebuilds what is there, its test passes before and after. Screen tasks have no test and compare with the settled page.

A builder that meets a fault outside its task repairs a small one in a commit of its own. It leaves a big one alone and reports it; see [What agents see on the way](#what-agents-see-on-the-way). Builders are told not to push, merge, or rebase. If a builder changes a file of another task in its wave, or a file outside its list that is riskier than its task, Apex refuses the work and starts the task again.

## Joined and tested

After each wave, Apex joins branches. Your `checks_quick` setting starts empty; when you fill it, those quick commands run after each wave. The full `checks` run after the last wave. On GitHub with `ci.yml`, GitHub runs full checks on an early draft pull request, and `gh` must be logged in or the run stops. Other projects run them on your machine.

## What you see

In an Orca chat, a tab `apex run 01-customer-address` shows one line per step; do not close it. Without an Orca chat, a question ends the run, and your session then asks you.

```text
base check passed at b3cf56cd
run 01-customer-address-b3cf56c-1 started: 01-customer-address, branch apex/v1-01-customer-address, 2 waves
worker T1 started (executor, sonnet)
worker T2 started (executor, sonnet)
worker T1 done
worker T2 done
wave 1 merged: 2/2 tasks, head 09ce596a
worker T3 started (executor, sonnet)
worker T3 done
gate started (final merge, then the checks)
[...]
gate: passed npm test · 1.4 s
gate: verified at 342d70d · 1/1 checks
[...]
run 01-customer-address-b3cf56c-1 done: the gate passed on 342d70d5
```

A *worker* is an agent of the run, and "gate" here means your tests rather than GitHub's `Review gate`. Look at the last line: `done`, `failed`, or `needs-owner` (your turn), and why.

Each agent has a tab too, and a panel in Orca shows them all together with their cost. See [Watch it in Orca](/docs/watch-it-in-orca/).

## An agent has a question

A builder asks your session, which answers technical questions itself from the plan and code and asks you only what is yours to decide. You answer in the chat. A builder waits up to four and a half hours for an answer; after that the run fails. Give a login or a permission in the builder's own tab, where its time limit keeps running.

## What agents see on the way

Agents read more of your code than they change, so they meet faults that have nothing to do with the work. A small one is repaired on the way, in a commit of its own. The others are written down.

When a run ends, and again after the final review, your session reads what the agents reported and decides which of it is real and worth doing. For those it opens issues with `gh`, under your GitHub account and without asking you first. It looks through the open issues before, so that nothing is filed twice, and it sets no label. The issue says what is wrong, where, the evidence, and how to mend it.

Some findings must not stand in a public place:

- anything about one computer, a person, a password or key, or another project
- a security weakness, until its repair is on the default branch
- whatever the session has doubts about

These go into a private repository, if the `AGENTS.md` of your project names one for this. If it names none, the session files nothing and tells you instead. `AGENTS.md` can also name a check that reads the text of an issue before it is published. Without one, the session tells you that the text was not checked.

If your issues are somewhere else, write in `AGENTS.md` how to file them. In a project without GitHub and without such a line, the finding stays in the report with the words `not filed`.

If you do not want issues to be opened, tell your session so before it builds. Opening an issue starts no work. Apart from the small faults that builders repair on the way, Apex works on something outside the phase only after your yes.

## When it does not go well

If a task fails, the run tab says why (`worker T1 failed: could not do it`), and the task starts again in a new folder and is told the reason. All tasks of a part together have 3 such new starts under your `rounds` setting.

If joined tests fail or branches conflict, another agent tries to mend them up to 2 times before your turn. A builder that is not done after 90 minutes is stopped, and the run fails. If one stands still or reaches its usage limit before that, your chat is told; see [Watch it in Orca](/docs/watch-it-in-orca/). Work that was not joined is never deleted by itself.

See [When something breaks](/docs/when-something-breaks/), [Pick up stopped work](/docs/pick-up-stopped-work/), and [How reviews work](/docs/how-reviews-work/).
