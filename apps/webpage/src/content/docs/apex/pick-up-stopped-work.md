---
title: Pick up stopped work
description: How to find where a phase or heal stopped, resume an interrupted run, pause or cancel work, and handle resume errors.
---

Apex keeps the state of your work on disk rather than in chat history, so any new session can pick up where you stopped.

## Find where you were

Ask for a summary of the last 7 days of documents, branches, and pull requests, along with every open issue and heal, without changing anything:

```text
/apex:recap
```

The session replies with one line per piece of work, any problems it found, and the next command to run, without running it. You can add a topic or another period, such as `/apex:recap the checkout, last 30 days`.

For a shorter answer, ask the agent to run `apex phase list`:

```text
v1/01-customer-address  executing  open
```

## Continue the phase

Open a new session in the project's main folder and type the command for the current stage:

| `apex phase list` says | Type |
|---|---|
| `-` or `discuss` | `/apex:discuss` |
| `premortem`, `planning`, `postmortem` | `/apex:premortem` (at the stop, `/apex:execute`) |
| `executing`, `reviewing`, `phase-review` | `/apex:execute` |

When only one phase is open, the command alone is enough. When several phases are open, name the milestone and phase:

```text
/apex:execute v1 --phase 1
```

To target one part of a phase, append the part number: `v1 --phase 1.2` refers to part 2 of phase 1. In a new session, you must also include the milestone name for a phase from an older milestone, because skills look for open phases only in the highest milestone. A session already working on that phase still finds it automatically.

Apex continues after the last finished step.

## Resume a cut run

Ask the agent to run `apex wave list` after a crash. A line with `active` and `dead` means the program stopped before the run finished:

```text
01-customer-address-dc8e614-1 part=01-customer-address branch=apex/v1-01-customer-address active pid=26084 dead workers=1/2 step=wave 1 (cut: `apex wave run --resume 01-customer-address-dc8e614-1` resumes it)
```

Resume the run from the agent's chat:

```text
/apex:execute
```

Your session picks up the run, and its Orca tab prints progress again:

```text
run 01-customer-address-dc8e614-1 resumed: 01-customer-address, branch apex/v1-01-customer-address, 2 waves
worker T2 done
worker T1 done
wave 1 merged: 2/2 tasks, head b3bbe743
worker T3 started (executor, sonnet)
[...]
run 01-customer-address-dc8e614-1 done: the gate passed on d7b18cb4
```

Work finished by any agent that kept going in the meantime is taken in.

## Pause it yourself

Say "pause the run" in the chat, or press `Ctrl+C` in the run's tab. Say "go on" or run execute again to continue, and the agent carries on in the same folder.

## What survives

| What happened | What is kept and how to go on |
|---|---|
| Chat closed in the talk or at the stop | Every decision already written down; run the command of the stage |
| Chat closed while agents build | The run continues in its tab until an agent asks a question or finishes; then start execute in a new session |
| Run tab closed or Orca restarted | Finished tasks, open agents, and folders; start execute again |
| Computer restarted | Committed work; start execute again |

Anything said only in the chat is lost, and uncommitted work from an agent is lost if its folder is gone too.

A run lives on the computer where it started. On another computer, you see the phase only if its documents were pushed, and you never see the run itself; enabling `docs_branch` pushes documents on every save. That setup works both for one person across two computers and for a team; see [Use it in a team](/docs/use-it-in-a-team/) for how to configure each clone.

## Check if old work is still worth it

Run a triage check in the agent's chat:

```text
/apex:catch-up
```

Name a branch, pull request, issue, or phase, or leave it blank to check your current branch; on the default branch, it lists the open work and asks which one. It checks whether the work is already merged, whether the problem is still there, and whether something else moved further along. It marks each part keep, drop, or fold into existing work, and asks before closing, deleting, or pushing anything.

## Continue a heal

Open heals show up in `apex phase list` as `v1/heal/01-wrong-total  open`. Ask the session to continue with that folder in `.apex/milestones/v1/heal/`; starting a heal with new words opens a new one.

## Give it up

During the first talk, say "cancel" and the phase's folder is deleted. When a phase came back to the talk and already has a `premortem.md` or a plan, its folder stays and is marked as cancelled. After the checks, run premortem, choose "back to the talk", and say "cancel"; the folder stays as history, and a cancelled phase cannot be opened again. While building, pause the run first, then ask the session to take the phase back to the talk and cancel it.

To drop only the folders of a run that has ended or is paused, ask the agent to run this in the folder where the phase was built:

```sh
apex wave remove --run 01-customer-address-dc8e614-1
```

It removes only that run's folders and tells you what it kept and why, such as `unmerged commits`. Use the commands below only for a kept folder whose work you are sure you do not want.

**A kept folder may hold work that was never joined, and deleting its branch with `git branch -D` loses that work.**

```sh
git worktree remove PATH
git branch -D apex-wt/...
```

## If it refuses

### The run already ended

If you see `run [...] ended needs-owner: there is nothing to resume` (or `ended done`, or `ended failed`), the run is finished and cannot be resumed. For `ended done` and `ended needs-owner`, start execute again, and tasks already joined are not built again. For `ended failed`, first tell the session what to do differently; the tries are used up, and starting again without a correction fails the same way.

### Another session is driving the run

If you see `run [...] is already running on apex/v1-01-customer-address (pid 29156): wait for it [...]`, the run is not dead. Wait for that session to finish.

### Orca stopped answering

If you see `Orca did not answer for [...] s ([...]); the workers are kept, resume with [...]`, Orca stopped answering while keeping the workers. Start Orca, then start execute again.

See [When something breaks](/docs/when-something-breaks/) for other messages.
