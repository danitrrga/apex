---
title: When something breaks
description: Find why Apex stopped, fix the most common errors and stalls, and report faults or security problems.
---

Most stops are meant: Apex stops instead of guessing, and the message names what is missing. Trying the same command again usually changes nothing when the message is the same, except when a check ran out of time or Orca did not answer.

Start by asking the session in the chat:

```chat
what stopped, and what do you need from me?
```

## Look for yourself

Ask the session to run any of these three commands:

- `apex phase list` shows which piece of work is open and which stage it is in.
- `apex wave list` shows whether a run stopped.
- `apex audit .apex/milestones/v1/phases/01-customer-address --last 5` shows the last five log entries with the reason.

A run ends as `done`, `failed`, or `needs-owner`. On `failed`, you say what to change. On `needs-owner`, the run has ended or is paused and names what it needs from you; after your answer, the session starts it again, and only a paused or cut run is resumed.

### `NOT RUN, NOT ARMED`

This phrase appears in many messages and means a check could not run because a prerequisite was missing: a program, a login, a setting, or anything to inspect. The check neither passed nor failed, and the rest of the line names what is missing. Supply it if you need that check; otherwise you can continue.

One case does block progress: if the final review cannot post its record to the pull request (for example because `gh` is missing or logged out), the review ends as `failed` even when the code itself is fine. Fix what the line reports, then run `/apex:execute` again.

## By what you see

### The pull request does not merge

Ask the session for `apex pr status 12`. Most often it reports `owner merges`, meaning you press merge on GitHub, or `stale: [...]`, meaning something was pushed after review; see [What the gate lets through](/docs/what-the-gate-lets-through/).

### Tries for the part are used up

`run [...] failed: rounds exhausted (3/3): T1 failed: the store has no delete (1 worktree kept)` means all tries for this part ran out. Tell the session what to do differently so it resets the count; saying only "again" fails the same way, and if the plan is wrong, say so to return to the talk. In `shop`, where the store could only save and read, you say: "add a delete to the store, that belongs to T1".

### Joined code still fails after two repairs

`run [...] needs-owner: mechanical limit exhausted (2/2), a merge conflict or a red check or gate: [...]` means two repairs did not make the joined work pass. Tell the session whether the test or the code is wrong; the joined work stays on the branch.

### Tests fail before any agent starts

`apex wave new: base 233a0c88 is red: [...]` means your tests fail on the base commit, so no agent started. Fix them on the default branch, commit, ask the session to bring that into the phase's branch, then run execute again. If tests pass for you locally, packages are usually missing from your `worktree_setup` setting; see [Settings](/docs/settings/).

### Build folder setup failed

`worktree setup failed: npm ci (exit 1, log ~/[...]/.apex-agent/worktree-setup.log)` means a setup command failed. Inspect that log, then fix the command or commit what it needs on the phase branch.

Two issues can make a command fail here even when it works in your main folder:

- **It timed out.** Each command has a fixed 15-minute limit with no setting to change it.
- **It left untracked or modified files behind.** The message then says `the worktree is not clean after the commands` and lists the files. Any generated output, such as `node_modules/`, must be in `.gitignore`, and the command must not modify git-tracked files. `npm install` can rewrite `package-lock.json`; use `npm ci`, which never does.

### Post-mortem has not run yet

`chain: not finished: the stage is planning and the plan is not small, so the post-mortem is owed` means the plan still needs its check. Run it in the chat:

```text
/apex:premortem
```

### Multiple phases are open

`no phase is bound to this session and 3 are open: [...]` means Apex needs the milestone and phase number (a name such as `gift-cards` does not work):

```text
/apex:execute v1 --phase 1
```

### Uncommitted changes in the build folder

`the integration checkout ~/[...]/v1-01-customer-address has uncommitted changes: commit or stash them first` means dirty files block the run. Commit them there if they belong to the work, or run `git stash -u` in that folder.

### It has been working for a long time and nothing moves

Check the agents' tabs in Orca for a login or confirmation prompt, and check your chat for an unanswered question or report. A builder stops automatically after 90 minutes.

Your chat is notified if an agent has been idle for 15 minutes, is waiting on you, or has hit its subscription usage limit. None of those notices stops a builder or extends its time limit. Only a second reviewer from another model provider is stopped on hitting its usage limit, at which point a Claude model takes over; see [Watch it in Orca](/docs/watch-it-in-orca/).

### Orca stopped answering or you closed the run tab

If you see `Orca did not answer for 300 s ([...]); the workers are kept, resume with [...]` or closed the tab, start Orca and run execute again; see [Pick up stopped work](/docs/pick-up-stopped-work/).

### GitHub CLI is not logged in

`CI cannot show it green: [...] (install or log in to gh)` appears when your project has `ci.yml`, because GitHub's result counts. Run `gh auth status`, then `gh auth login`.

### Base checks timed out

`NOT RUN: the base checks at [...] did not finish: [...] timed out after 1200 s. That is the machine, not the code: [...]` means the computer was busy. Try again when it has less to do, or raise your `check_timeout_s` setting in [Settings](/docs/settings/).

For refusals about settings, Orca, or tests during setup, see [Install Apex](/docs/install/).

## A fault of Apex

If you see `script error: [...]` or a Python traceback, open an issue in `danitrrga/apex` on GitHub with the last lines of the tab. Never edit files in `.apex/` to get past a stop.

## Report a security problem

Do not report a security problem in a public issue. Open the repository on GitHub, then Security, then "Report a vulnerability"; only the maintainer sees it.
