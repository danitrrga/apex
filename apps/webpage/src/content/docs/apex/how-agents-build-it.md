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

Each builder receives its task, `context.md`, and `plan.md`, without the chat history. For new behavior, the builder writes a test first, watches it fail, and then writes the implementation. When a task only refactors existing behavior, its test passes both before and after. Screen tasks have no test and are compared against the settled reference page.

If a builder runs into a bug outside its task, it fixes a small one in a separate commit. It leaves a larger one alone and reports it; see [What agents see on the way](#what-agents-see-on-the-way). Builders are instructed not to push, merge, or rebase. If a builder edits a file belonging to another task in the same wave, or an unlisted file riskier than its task, Apex rejects the work and restarts that task.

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

Each agent gets its own tab too (see [Watch it in Orca](/docs/watch-it-in-orca/)), and [the sidebar in Orca](/docs/the-sidebar/) shows all of them together with their cost.

## An agent has a question

A builder asks your session, which answers technical questions itself from the plan and code and asks you only what is yours to decide. You answer in the chat. A builder waits up to four and a half hours for an answer; after that the run fails. Give a login or a permission in the builder's own tab, where its time limit keeps running.

## What agents see on the way

Agents read more of your codebase than they modify, so they spot bugs unrelated to the current phase. Small bugs get fixed along the way in a separate commit; everything else is recorded.

When a run finishes, and again after the final review, your session reviews what the agents reported and decides which findings are real and worth acting on. For those, it opens GitHub issues via `gh` under your account without asking first. It checks existing open issues first to avoid duplicates and sets no labels. Each issue explains what is wrong, where it is, the evidence, and how to fix it.

Some findings must not be posted publicly:

- anything specific to one machine, a person, a password or key, or another project
- a security vulnerability, until its fix is on the default branch
- anything the session is unsure about

Those findings go to a private repository if your project's `AGENTS.md` names one for that purpose; otherwise, the session files nothing and reports them to you instead. `AGENTS.md` can also specify a check that scans issue text before publishing; if none is configured, the session tells you that the text was not checked.

If you track issues outside GitHub, document how to file them in `AGENTS.md`. In a project without GitHub and without those instructions, the finding stays in the report marked `not filed`.

If you do not want issues opened automatically, tell your session before building. Filing an issue does not start any work. Aside from the small fixes builders make along the way, Apex never works on anything outside the phase without your approval.

## When it does not go well

If a task fails, the run tab prints why (`worker T1 failed: could not do it`), and Apex restarts the task in a fresh folder with the failure reason included. All tasks in a part share a budget of 3 retries under your `rounds` setting.

If tests fail after merging or branches conflict, another agent attempts to fix them up to 2 times before handing back to you. A builder that has not finished after 90 minutes is stopped and the run fails. If a builder stalls or hits its usage limit before then, Apex notifies your chat; see [Watch it in Orca](/docs/watch-it-in-orca/). Unmerged work is never deleted automatically.

See [When something breaks](/docs/when-something-breaks/), [Pick up stopped work](/docs/pick-up-stopped-work/), and [How reviews work](/docs/how-reviews-work/).
