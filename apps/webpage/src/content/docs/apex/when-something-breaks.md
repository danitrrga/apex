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

You meet these words in many messages. They mean that a check could not run because something was missing: a program, a login, a setting, or simply anything to look at. It did not pass and it did not fail. The rest of the line names what is missing. Provide it if you need that check; otherwise you can go on.

One case does hold you up: the final review cannot put its record on the pull request, for example because `gh` is missing or not logged in. Then the review ends as `failed`, although the code may be fine. Repair what the line names, and start `/apex:execute` again.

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

`worktree setup failed: npm ci (exit 1, log ~/[...]/.apex-agent/worktree-setup.log)` means a setup command failed. Read that log, then correct the command or commit what it needs on the phase's branch.

The command may work in your own folder and still fail here, for two reasons:

- **It took too long.** Each command has 15 minutes. No setting changes that.
- **It left something behind.** The message then says `the worktree is not clean after the commands` and lists the files. Whatever the command creates, such as `node_modules/`, must stand in `.gitignore`, and it must not change a file that git tracks. `npm install` can rewrite `package-lock.json`; use `npm ci`, which never does.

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

Check the agents' tabs in Orca for a login or confirmation prompt, and check the chat for a waiting question or report. A builder stops on its own after 90 minutes.

Your chat is told when an agent has done nothing for 15 minutes, waits for you, or has reached the usage limit of its subscription. None of this stops a builder or gives it more time. Only a second reviewer from another model maker is stopped at its usage limit, and a Claude model takes over; see [Watch it in Orca](/docs/watch-it-in-orca/).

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
