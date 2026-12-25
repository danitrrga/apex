---
title: Say what your project is for
description: Write the short project documents Apex reads before discussing work, so agents know what your project is for and what it is not.
---

Your code shows what exists today, not what you decided against. When you talk about a piece of work, Apex starts from a few short documents about your project.

Start one conversation in the agent's chat to write them:

```text
/apex:setup-documents
```

Only you can start this command by typing it; no agent runs it on its own. Codex and Antigravity have no `/apex:` slash commands, so ask for the `setup-documents` skill by name there.

## What it writes

The conversation creates four files in `.apex/`:

| File | Says |
|---|---|
| `project.md` | What the project is for, its main parts, and where things are |
| `durable/identity.md` | What the project is, who it is for, and what it is not |
| `durable/value.md` | The problem, who has it, and why this over alternatives |
| `durable/philosophy.md` | Your principles and the trade-offs you took |

## When to run it

This works in any git repository, whether the project is new or old, alone or in a team, on GitHub or without it.

You do not need these files to try Apex, since everything works without them. If a document is missing or `project.md` is still blank, the discussion notes it in one line and lets you skip it.

## How the conversation goes

1. The session reads what already exists in the repository (documents, README files, folders, and recent commits) and summarizes what it found in a few lines.
2. It asks one short question at a time in your language: what the project is and who it is for, what it is not, the problem and how people cope with it today, why this over alternatives, your principles with a case for each, and your trade-offs. When code exists, it also proposes the main parts. It asks for your view first, and only then notes where the files say something different. Saying "I don't know" closes the topic, and stopping at any time is fine.
3. It reads each document back so you can confirm or correct it. Anything you did not confirm is left out, and an empty section says `Not decided yet.`
4. Before writing anything, it tells you where the documents will be kept and who can read them, then waits for your yes. Without it, nothing is written.
5. It writes and saves the files, names each file and what is still open, and starts nothing else.

## Who can read them

Weigh where the files go before you confirm:

- Working alone by default, they stay in git on your computer until you push the branch.
- In a team, or when your `docs_branch` setting is set, they are pushed right away to the default branch or to `apex-docs`; see [Use it in a team](/docs/use-it-in-a-team/).
- With no remote, or with `.apex/` ignored by git when your `docs_branch` setting is off, they stay only on your computer.
- In a public repository, anyone can read them once pushed.

In a public repository, your git name and email address become public along with the documents, because git records both in every commit. To avoid that, configure a different address for this repository before approving (GitHub offers a private address under Settings > Emails).

The session never writes a name, email address, or secret into the documents on its own, and lets you know if your answers contain one.

## An example in `shop`

When asked what `shop` is not, you answer: "No marketplace: only our own products." That line goes into `durable/identity.md` under "What it is not". Later, if someone asks to let outside sellers list products, the talk starts from that decision.

## Updating the documents later

Run the command again whenever something changes. The session shows what is already written, asks what no longer holds, and edits only what you change.

## If it goes wrong

### The folder is not a git repository

The session tells you the folder is not a git repository and stops. Run `git init` first, then run the command again.

### Saving the files is refused

The session passes on the reason, whoever gives it, and the written files stay on disk so you can fix the problem. The reason can also come from Apex, for example when this clone is not set up for `apex-docs`, in which case it names the command to run.
