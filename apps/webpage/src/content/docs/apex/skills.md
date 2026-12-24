---
title: "Skills"
description: "The skills you work with in Apex, what may follow each one, what you get, what it writes, and what comes next."
---

You work with Apex through *skills*. A skill is a set of instructions that your coding agent loads when you ask for it. In Claude Code you type its name in the chat:

```text
/apex:discuss customers can save an address
```

You can also say it in words, such as "let's discuss saved addresses" or "execute". Only `setup-documents` has to be typed in Claude Code. Codex and Antigravity have no `/apex:` commands, so there you ask for the skill by its name, for example "use the skill discuss: customers can save an address". See [Install Apex](/docs/install/) for how to use Apex from those two.

The commands that begin with `apex`, such as `apex phase list`, are something else. The skills call them for you; see [Commands](/docs/commands/).

## The skills at a glance

| Skill | Use it when | What comes next |
|---|---|---|
| `/apex:discuss` | You want something built and have to settle what | `/apex:premortem` |
| `/apex:premortem` | You have said all you want to say about it | `/apex:execute` |
| `/apex:execute` | You have read the plan and want it built | The pull request is merged |
| `/apex:heal` | Something is broken or untidy | You commit it as usual |
| `/apex:recap` | You come back and have lost track | The command it names |
| `/apex:catch-up` | Old work lies around and may not be needed any more | Your yes or no to what it proposes |
| `/apex:gather-context` | You want an area explored before you decide anything | `/apex:discuss`, if you want to go on |
| `/apex:wayfinder` | You do not know how big something is | The way you chose |
| `/apex:setup-documents` | Apex should know what your project is for | `/apex:discuss`, whenever you like |

The first three belong together, in this order. They carry one *phase*, which is what Apex calls one piece of work, from the first talk to a pull request. The others stand alone.

## Which ones start by themselves

Planning, building, and heals start only on your word. That holds for `premortem`, `execute`, and `heal`, and `recap` and `catch-up` wait for your word too.

`setup-documents` is stricter still: no agent and no other skill may start it.

An agent may use `gather-context` and `wayfinder` by itself, because `discuss` needs both. They read and ask. After the question of `wayfinder`, the work can begin at once: if you choose plain Claude or a heal, your answer is the yes to do it.

## Naming the phase

Four skills work on a phase: `discuss`, `premortem`, `execute`, and `gather-context`. When only one phase is open, you type nothing after the skill. When several are open, name the version and the number:

```text
/apex:execute v1 --phase 1
```

A phase can be cut into parts. Part 2 of phase 1 is `v1 --phase 1.2`. A name such as `customer-address` does not work here.

## `/apex:discuss`

Starts the talk about a piece of work, or continues one.

- **After it:** what you want, in your own words. In a team, begin with the number of the issue: `#42 customers can save an address`. To continue a talk, name the phase or type nothing.
- **What you get:** a short summary of what agents read in your project, a question about the size of the work, and then numbered questions in rounds.
- **What it writes:** the folder of the phase in `.apex/`, with your decisions in `context.md`, what was read in `research/`, and drawn screens in `demo/`. No code.
- **Next:** `/apex:premortem` closes the talk.

The size decides what is made: Apex can also tell you that this needs no plan at all. [Planning with you](/docs/planning-with-you/) lists the six sizes.

## `/apex:premortem`

Closes the talk, has the idea checked, has the plan written, and has the plan checked. Typing it is your signature under the talk.

- **After it:** nothing, or the phase. You can add `model:` and a name to have the checks made by another model.
- **What you get:** one message with what Apex understood, what the checks found, and the plan. There it stops and waits for you.
- **What it writes:** `premortem.md`, `plan.md`, and `postmortem.md` in the folder of the phase. A small plan gets no `postmortem.md`. No code.
- **Next:** `/apex:execute`, a new plan, or back to the talk.

This has both checks made by Opus:

```text
/apex:premortem model: opus
```

The name counts for the two checks only; the planner keeps its model. A Claude model is written by its short name: `opus`, `sonnet`, `haiku`, or `fable`. A model from another maker, such as `gemini-4-neon`, runs in its own program through Orca, so it needs both. To change a model for good, use [Settings](/docs/settings/).

If you type `/apex:premortem` again while the phase waits for your decision, you get the same message once more.

## `/apex:execute`

Builds the plan, shows you the result, has it reviewed, and opens the pull request.

- **After it:** nothing, or the phase.
- **What you get:** a report after each part, questions that only you can answer, and at the end a pull request, or a finished branch without GitHub.
- **What it writes:** the code on a branch of its own, the log of the phase, and the record of the review. When you made a decision that outlives the work, it also writes a file in `.apex/adr/`.
- **Next:** GitHub merges the pull request, or you do; see [What the gate lets through](/docs/what-the-gate-lets-through/).

The same command picks up work that stopped; see [Pick up stopped work](/docs/pick-up-stopped-work/). It needs the Orca app.

## `/apex:heal`

Opens a *heal*, a session that repairs or tidies up. It has a short note on what is in and out, and none of the stages and checks of a phase.

- **After it:** what is broken, such as `the total of the cart is wrong with a discount`. Without it, you are asked.
- **What you get:** a proposed name, then the repair.
- **What it writes:** `plan.md` and `status.md` in a folder of the heal, and the repair in your code.
- **Next:** you say when it is done, and commit it as you always do.

See [Fix something small](/docs/fix-something-small/).

## `/apex:recap`

Tells you where things stand. It changes nothing.

- **After it:** nothing, a topic, or a period. Without a period it looks back 7 days.
- **What you get:** at most five points on where the work stands, one line for each piece of work, the problems that keep coming back, and the one command to type next.
- **What it writes:** nothing.
- **Next:** the command it names. It never runs that command for you.

```text
/apex:recap the checkout, last 30 days
```

When you name a topic, it also searches the history of the code, the pull requests, and the issues for what was tried before and did not hold. Open issues are read every time.

## `/apex:catch-up`

Judges whether old work is still worth finishing. `recap` tells you what has been going on; `catch-up` says whether it should go on.

- **After it:** a branch, a pull request, an issue, a phase, or a heal. Without it, it takes the branch you are on, or lists the open work and asks.
- **What you get:** the verdict drop or continue with its evidence, and a table of every part of the work with keep, drop, or fold.
- **What it writes:** nothing before your yes. With it, it closes, removes, or brings up to date what the report named.
- **Next:** your answer to its one proposed step.

See [Pick up stopped work](/docs/pick-up-stopped-work/).

## `/apex:gather-context`

Sends up to four agents to read about a theme from separate sides, and gives you one brief. `discuss` does this by itself at the start, so you need it only when you want to know an area without starting work, or to dig deeper during a talk.

- **After it:** only a phase, such as `v1 --phase 1`, or nothing. Say the theme in the chat, not after the skill, because it would be read as a phase.
- **What you get:** a brief of about 25 lines. It says where the area sits in the project, what was checked and where it stands in the code, what was not checked, where documents and code disagree, and which questions the code cannot answer.
- **What it writes:** one file for each side in the `research/` folder of the phase. If you name no phase, it takes the one your session already works on. When there is none, it writes nothing.
- **Next:** whatever you decide. It decides nothing and builds nothing.

You can ask for it in one sentence:

```chat
gather context on how the cart works out discounts
```

One agent always looks at the project as a whole and one maps the area. The others read your rules and earlier decisions, the history with its pull requests and issues, the screens, or the web when the theme names a technology your code does not use yet.

## `/apex:wayfinder`

Helps you when you cannot tell how big something is. `discuss` calls it once after reading, and you can also ask for it directly.

- **After it:** the topic.
- **What you get:** one question with the possible sizes, what each one means for you, and a recommendation with its reason.
- **What it writes:** after your yes, the folder for the size you chose: a heal, a phase, several phases, or a milestone.
- **Next:** `/apex:discuss` for a phase, or the work itself for something tiny.

```text
/apex:wayfinder customers can pay in other currencies
```

The six sizes are explained in [Planning with you](/docs/planning-with-you/).

## `/apex:setup-documents`

Asks you what the project is for and writes it down in four short documents.

- **After it:** nothing.
- **What you get:** one short question at a time, then each document read back to you.
- **What it writes:** `project.md`, `durable/identity.md`, `durable/value.md`, and `durable/philosophy.md` in `.apex/`, after you have said yes to where they are kept.
- **Next:** nothing has to follow. Every later talk starts from these documents.

See [Say what your project is for](/docs/say-what-your-project-is-for/).
