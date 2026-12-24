---
title: Your first piece of work
description: Walk through an Apex phase in shop from /apex:discuss to a reviewed and merged pull request.
---

A piece of work in Apex uses three commands in order: `/apex:discuss`, `/apex:premortem`, and `/apex:execute`, with your answers in between.

Apex tracks one piece of work as a *phase*: a folder in `.apex/`, a branch, and a pull request. Pick something small but real for your first run (a few files, no new screen) after [Install Apex](/docs/install/). Until `/apex:execute`, no branch is created and no code is written.

## Say what you want

Start a new Claude Code session in `~/code/shop`, as a chat in Orca so that questions from the build can reach you. Describe the work:

```text
/apex:discuss customers can save an address
```

Apex may note in one line that project documents are missing and name `/apex:setup-documents`; skipping is fine (see [Say what your project is for](/docs/say-what-your-project-is-for/)).

It reads the code, recommends a size, and asks you to choose; pick "this phase". [Planning with you](/docs/planning-with-you/) explains all six sizes.

## Answer the questions

Questions are numbered and arrive in rounds, with a letter per option:

```text
**Q1** - **<question title>**: <question body>

a. <option>: <what it implies>
b. <option>: <what it implies>
```

Answer in one line or in your own words:

```chat
1 a; 2 b (only at the checkout)
```

You can ask back and change your mind; only a decision is written down. See [Planning with you](/docs/planning-with-you/).

## Close the talk

Confirm what was discussed and start planning:

```text
/apex:premortem
```

Usually nothing is asked of you here; if a check finds a problem with the talk, Apex comes back to you. Agents challenge the idea, write a plan, and challenge the plan (a small plan skips that last check).

## Read, then decide

Apex stops with one message containing four parts: what it understood told back to you, what a fact check found, what the challenges raised as numbered questions, and the plan.

You can reply in three ways:

- `/apex:execute` builds it.
- Accept an objection to the plan, and it is planned again.
- Change anything else, for example "that is not what I meant: ...", and you return to the talk.

Everything is on disk, so you can wait and run `/apex:execute` in a new session the next day.

## Build it

Approve the code work and start the build (this step needs Orca):

```text
/apex:execute
```

Apex creates a branch such as `apex/v1-01-customer-address` in its own folder, leaving `~/code/shop` on its branch. Your tests run first on the untouched code; failing tests stop the run.

Agents then build the work. Follow along in Orca's `apex run 01-customer-address` tab; do not close it. Your chat stays quiet until an agent asks a question or finishes. See [How agents build it](/docs/how-agents-build-it/), and [Watch it in Orca](/docs/watch-it-in-orca/) for everything you can see there.

## Look at the result

Apex prints a one-screen report. It always has the same parts:

| Heading | What stands there |
|---|---|
| Parcel | The severity of the whole change. *Parcel* is Apex's word for all changes of a phase together. Before the final review it says `not computed yet` |
| Goal | The problem this work solves |
| Done | What works, one line for each task, and what the tests and the review found |
| Assumptions taken without asking | What Apex decided by itself, and why |
| Outside | Faults it saw that are not part of this work, each with its issue number or `not filed` |
| Evidence | The commit that was tested, the command, and its result |
| PR | The pull request, once there is one |

Read the assumptions first: there Apex decided for you.

For the faults under "Outside", Apex may open issues in your repository, under your GitHub account and without asking first. [How agents build it](/docs/how-agents-build-it/) says which ones.

If the work includes a screen or something you asked to see first, Apex waits for your answer. You have four:

- **It is good.** The next part begins, or the final review after the last one.
- **Something is wrong.** Say what, and it is repaired.
- **I want it differently.** It was built as agreed, and now you prefer another value, size, or wording. Apex writes your decision down, has the plan changed and checked again, and then corrects the work. It stops once more only if that check finds a problem.
- **This is not what I meant.** You go back to the talk.

Otherwise it continues by itself. You can still object later: your objection is saved at once and done before the next part starts, and the phase does not close before that.

## Review and merge

Apex pushes the branch, opens a pull request, has everything reviewed once, repairs the serious findings, lists the rest for you, and posts the review record on the pull request. This runs in a second tab, `apex close 01-customer-address`; do not close that one either.

The text of the pull request is the same report, filled once for the whole phase. In a public repository it does not tell everything. The findings of the review are only counted there, as repaired or not repaired, and so are faults outside the work that should stay private. Your chat has them in full.

GitHub merges by itself once your tests and the `Review gate` check on GitHub are green. You merge yourself for critical changes (files in folders such as `auth/`, `payments/`, or `migrations/`, `package.json`, `.github/`, among others) or when automatic merge is not set up; see [What the gate lets through](/docs/what-the-gate-lets-through/). Without GitHub, Apex leaves a finished branch and the merge line for you to run.

In your chat in `~/code/shop`, ask the agent to run `apex phase list`:

```text
v1/01-customer-address  closed  done
```

With GitHub, `closed` means the pull request exists and is reviewed; the merge may come minutes later. After the merge, run `git pull --no-rebase` in `~/code/shop`, because Apex saved its documents on your local `main` meanwhile. Then `plasma prune --apply` removes the extra folder the code was built in; without Plasma, see [Use it without Plasma](/docs/use-it-without-plasma/). The record in `.apex/` stays.

To see what the phase used, ask for its cost; see [Watch it in Orca](/docs/watch-it-in-orca/).

## Stop, pause, or cancel

- During the talk or at the stop: close the session; nothing else is needed.
- While building: say "pause the run", and "go on" to continue.
- During the first talk: say "cancel" to delete the phase folder. After the checks it is kept and marked as cancelled.

To continue another day, see [Pick up stopped work](/docs/pick-up-stopped-work/). If Apex stops by itself and states why, see [When something breaks](/docs/when-something-breaks/).
