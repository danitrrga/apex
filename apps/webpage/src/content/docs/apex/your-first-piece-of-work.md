---
title: Your first piece of work
description: Walk through an Apex phase in shop from /apex:discuss to a reviewed and merged pull request.
---

A piece of work in Apex uses three commands in order: `/apex:discuss`, `/apex:premortem`, and `/apex:execute`, with your answers in between.

Apex tracks one piece of work as a *phase*: a folder in `.apex/`, a branch, and a pull request. Pick something small but real for your first run (a few files, no new screen) after [Install Apex](/docs/install/). Until `/apex:execute`, no branch is created and no code is written.

## Say what you want

Start a new Claude Code session in `~/code/shop` as a chat in Orca so questions from the build can reach you. Describe the work:

```text
/apex:discuss customers can save an address
```

Apex may note in one line that project documents are missing and name `/apex:setup-documents`; skipping is fine (see [Say what your project is for](/docs/say-what-your-project-is-for/)).

Apex reads the code, recommends a size, and asks you to choose; pick "this phase". [Planning with you](/docs/planning-with-you/) explains all six sizes.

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

Usually nothing is asked of you here; if a check finds a problem with the discussion, Apex comes back to you. Agents challenge the idea, write a plan, and challenge the plan (a small plan skips that last check).

## Read, then decide

Apex stops with one message containing four parts: what it understood told back to you, what a fact check found, what the challenges raised as numbered questions, and the plan.

You can reply in three ways:

- Send `/apex:execute` to start the build.
- Accept an objection to the plan, and Apex plans the phase again.
- Change anything else, such as "that is not what I meant: ...", to return to the discussion.

Everything is on disk, so you can wait and run `/apex:execute` in a new session the next day.

## Build it

Approve the code work and start the build (this step needs Orca):

```text
/apex:execute
```

Apex creates a branch such as `apex/v1-01-customer-address` in its own worktree folder, leaving `~/code/shop` on its current branch. Your tests run first on the untouched code; if they fail, the run stops.

Agents then build the work. Follow progress in Orca's `apex run 01-customer-address` tab; do not close it. Your chat stays quiet until an agent asks a question or finishes. See [How agents build it](/docs/how-agents-build-it/), and [Watch it in Orca](/docs/watch-it-in-orca/) for everything you can watch there.

## Look at the result

Apex prints a one-screen report with the same sections every time:

| Heading | What it shows |
|---|---|
| Parcel | The severity of the whole change. *Parcel* is Apex's term for all changes in a phase together. Before the final review it says `not computed yet` |
| Goal | The problem this work solves |
| Done | What works (one line per task) along with what the tests and review found |
| Assumptions taken without asking | Decisions Apex made on its own, and why |
| Outside | Problems noticed outside this work, each with its issue number or `not filed` |
| Evidence | The tested commit, the command run, and its result |
| PR | The pull request, once opened |

Read the assumptions first, since those are places where Apex decided for you.

For problems listed under "Outside", Apex may open issues in your repository under your GitHub account without asking first; see [How agents build it](/docs/how-agents-build-it/) for which ones qualify.

If the work touches a screen or something you asked to review first, Apex waits for your response. You have four choices:

- **It is good.** The next part begins, or the final review starts after the last part.
- **Something is wrong.** Say what is wrong, and Apex fixes it.
- **I want it differently.** It matches what was agreed, but you prefer a different value, size, or wording. Apex records your decision, updates and re-checks the plan, and then updates the code. Apex stops again only if that check finds a problem.
- **This is not what I meant.** You return to the discussion.

Otherwise, Apex continues automatically. You can still object later: your objection is recorded right away and handled before the next part starts, and the phase does not close until it is resolved.

## Review and merge

Apex pushes the branch, opens a pull request, has the whole change reviewed once, fixes the serious findings, lists the remaining ones for you, and posts the review record on the pull request. This runs in a second tab, `apex close 01-customer-address`; do not close it either.

The pull request description uses the same report format, summarizing the whole phase. In a public repository it omits details: review findings appear only as counts of repaired and unrepaired items, and out-of-scope faults that should stay private are only counted as well. Your chat shows everything in full.

GitHub merges the pull request automatically once your tests and the `Review gate` check pass. You merge yourself for critical changes (files in folders such as `auth/`, `payments/`, or `migrations/`, as well as `package.json`, `.github/`, and similar paths) or when auto-merge is not configured; see [What the gate lets through](/docs/what-the-gate-lets-through/). Without GitHub, Apex leaves a finished branch and prints the merge command for you to run.

In your chat in `~/code/shop`, ask the agent to run `apex phase list`:

```text
v1/01-customer-address  closed  done
```

With GitHub, `closed` means the pull request has been opened and reviewed; the merge may follow minutes later. After the merge, run `git pull --no-rebase` in `~/code/shop`, because Apex committed its documents on your local `main` in the meantime. Then run `plasma prune --apply` to remove the extra build folder; without Plasma, see [Use it without Plasma](/docs/use-it-without-plasma/). The record in `.apex/` stays.

To check what the phase cost, ask for its cost; see [Watch it in Orca](/docs/watch-it-in-orca/).

## Stop, pause, or cancel

- During the talk or at the stop: close the session; nothing else is needed.
- While building: say "pause the run", and "go on" to continue.
- During the first discussion: say "cancel" to delete the phase folder. Once the checks have run, the folder is kept and marked as cancelled.

To continue another day, see [Pick up stopped work](/docs/pick-up-stopped-work/). If Apex stops by itself and states why, see [When something breaks](/docs/when-something-breaks/).
