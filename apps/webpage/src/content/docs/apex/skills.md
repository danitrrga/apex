---
title: "Skills"
description: "The skills you work with in Apex, what may follow each one, what you get, what it writes, and what comes next."
---

You work with Apex through *skills*. A skill is a set of instructions your coding agent loads when you ask for it. In Claude Code, type its name in chat:

```text
/apex:discuss customers can save an address
```

You can also ask in plain words, such as "let's discuss saved addresses" or "execute". Only `setup-documents` must be typed in Claude Code. Codex and Antigravity have no `/apex:` commands, so ask for the skill by name there, such as "use the skill discuss: customers can save an address". See [Install Apex](/docs/install/) for how to use Apex from those two.

Commands starting with `apex`, such as `apex phase list`, are separate: the skills call them for you; see [Commands](/docs/commands/).

## The skills at a glance

| Skill | Use it when | What comes next |
|---|---|---|
| `/apex:discuss` | You want something built and need to settle what | `/apex:premortem` |
| `/apex:premortem` | You have covered everything you want to say about it | `/apex:execute` |
| `/apex:execute` | You have reviewed the plan and want it built | The pull request is merged |
| `/apex:heal` | Something is broken or untidy | You commit it as usual |
| `/apex:recap` | You have lost track of where work stands | The command it names |
| `/apex:catch-up` | Old work is sitting around and may no longer be needed | Your yes or no to what it proposes |
| `/apex:gather-context` | You want an area explored before deciding anything | `/apex:discuss`, if you want to go on |
| `/apex:wayfinder` | You are unsure how big a task is | The path you chose |
| `/apex:setup-documents` | You want Apex to know what your project is for | `/apex:discuss`, whenever you like |

The first three work together in that order, carrying one *phase* (Apex's term for a piece of work) from the first discussion to a pull request. The remaining skills stand on their own.

## Which ones start by themselves

Planning, building, and heals start only when you ask for them. That applies to `premortem`, `execute`, and `heal`, and `recap` and `catch-up` wait for your word too.

`setup-documents` is stricter still: no agent and no other skill is allowed to start it.

An agent may invoke `gather-context` and `wayfinder` on its own, because `discuss` needs both. They read and ask. After `wayfinder` asks its question, work can start right away: if you pick plain Claude or a heal, your answer counts as approval to proceed.

## Naming the phase

Four skills operate on a phase: `discuss`, `premortem`, `execute`, and `gather-context`. When only one phase is open, type nothing after the skill. When several are open, pass the milestone and phase number:

```text
/apex:execute v1 --phase 1
```

A phase can be split into parts: part 2 of phase 1 is `v1 --phase 1.2`. A phase name such as `customer-address` does not work here.

## `/apex:discuss`

Starts a discussion about a piece of work, or continues an existing one.

- **After it:** what you want, in your own words. In a team, start with the issue number: `#42 customers can save an address`. To continue a discussion, name the phase or pass nothing.
- **What you get:** a short summary of what agents read in your project, a question about the size of the work, and numbered questions in rounds.
- **What it writes:** the phase folder in `.apex/`, storing your decisions in `context.md`, research notes in `research/`, and screen mockups in `demo/`. No code.
- **Next:** `/apex:premortem` closes the discussion.

The size you pick determines what gets created: Apex can also recommend doing the work with no plan at all. [Planning with you](/docs/planning-with-you/) lists all six sizes.

## `/apex:premortem`

Closes the discussion, checks the idea, writes the plan, and checks the plan. Running it signs off on the discussion.

- **After it:** nothing, or the phase. You can add `model:` and a model name to run the checks on a different model.
- **What you get:** one message summarizing what Apex understood, what the checks found, and the plan. Apex then stops and waits for you.
- **What it writes:** `premortem.md`, `plan.md`, and `postmortem.md` in the phase folder. A small plan gets no `postmortem.md`. No code.
- **Next:** `/apex:execute`, a replan, or back to the discussion.

This runs both checks on Opus:

```text
/apex:premortem model: opus
```

That override applies to the two checks only; the planner keeps its configured model. Write a Claude model by its short name: `opus`, `sonnet`, `haiku`, or `fable`. A model from another provider, such as `gemini-4-neon-high`, runs in its own program through Orca, so both must be available. To change a model permanently, edit [Settings](/docs/settings/).

If you run `/apex:premortem` again while the phase is waiting for your decision, Apex prints the same summary again.

## `/apex:execute`

Builds the plan, shows you the result, runs the review, and opens the pull request.

- **After it:** nothing, or the phase.
- **What you get:** a report after each part, questions only you can answer, and at the end a pull request (or a finished branch without GitHub).
- **What it writes:** the code on its own branch, the phase log, and the review record. If you made a decision that outlives the phase, it also writes a file in `.apex/adr/`.
- **Next:** GitHub merges the pull request, or you merge it yourself; see [What the gate lets through](/docs/what-the-gate-lets-through/).

The same command resumes stopped work; see [Pick up stopped work](/docs/pick-up-stopped-work/). It requires the Orca app.

## `/apex:heal`

Opens a *heal*, a focused session for repairs or cleanup. It writes a short note on what is in and out of scope, without the stages and checks of a phase.

- **After it:** what is broken, such as `the total of the cart is wrong with a discount`. If omitted, the session asks.
- **What you get:** a proposed short name, then the fix.
- **What it writes:** `plan.md` and `status.md` in the heal's folder, plus the code fix.
- **Next:** confirm when it is done, and commit as usual.

See [Fix something small](/docs/fix-something-small/).

## `/apex:recap`

Summarizes where work stands without changing anything.

- **After it:** nothing, a topic, or a time period. Without a period, it looks back 7 days.
- **What you get:** at most five points on current status, one line per piece of work, recurring problems, and the single command to run next.
- **What it writes:** nothing.
- **Next:** the command it names; it never runs that command for you.

```text
/apex:recap the checkout, last 30 days
```

When you give a topic, it also searches git history, pull requests, and issues for earlier attempts that did not stick. Open issues are checked every time.

## `/apex:catch-up`

Evaluates whether older work is still worth finishing. While `recap` reports what has been happening, `catch-up` judges whether to continue it.

- **After it:** a branch, pull request, issue, phase, or heal. If omitted, it checks your current branch, or lists open work and asks.
- **What you get:** a drop or continue verdict with evidence, plus a table rating each part of the work as keep, drop, or fold.
- **What it writes:** nothing until you approve. Once you approve, it closes, removes, or updates whatever the report listed.
- **Next:** your reply to its single proposed action.

See [Pick up stopped work](/docs/pick-up-stopped-work/).

## `/apex:gather-context`

Dispatches up to four agents to investigate a topic from different angles and returns one brief. `discuss` runs this automatically at the start, so use it directly only when you want to explore an area without starting work, or to dig deeper during a discussion.

- **After it:** a phase (such as `v1 --phase 1`), a topic in your own words, or nothing. Any text that does not name a phase is treated as the topic.
- **What you get:** a brief of about 25 lines covering where the area lives in the project, what was checked and where it sits in code, what was not checked, where documents and code disagree, and which questions the code cannot answer.
- **What it writes:** one file per angle in the phase's `research/` folder. If you omit a phase, it uses the phase your session is already working on; if there is none, it writes nothing.
- **Next:** whatever you decide. It makes no decisions and builds nothing.

You can ask for it in one sentence:

```chat
gather context on how the cart works out discounts
```

One agent always surveys the project as a whole and one maps the target area. The others inspect your rules and past decisions, git history with its pull requests and issues, existing screens, or the web when the topic involves a technology your codebase does not use yet.

## `/apex:wayfinder`

Helps when you are unsure how big a task is. `discuss` invokes it once after reading, and you can also call it directly.

- **After it:** the topic.
- **What you get:** one question listing the applicable sizes, what each means for you, and a recommendation with reasoning.
- **What it writes:** once you choose, the folder for that size: a heal, a phase, several phases, or a milestone.
- **Next:** `/apex:discuss` for a phase, or the work itself for something tiny.

```text
/apex:wayfinder customers can pay in other currencies
```

All six sizes are explained in [Planning with you](/docs/planning-with-you/).

## `/apex:setup-documents`

Interviews you about what the project is for and records it in four short documents.

- **After it:** nothing.
- **What you get:** one short question at a time, followed by a read-back of each document.
- **What it writes:** `project.md`, `durable/identity.md`, `durable/value.md`, and `durable/philosophy.md` in `.apex/`, once you confirm where they will be stored.
- **Next:** nothing is required. Every later discussion starts from these documents.

See [Say what your project is for](/docs/say-what-your-project-is-for/).
