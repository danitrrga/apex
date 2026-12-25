---
title: Planning with you
description: How Apex talks through a piece of work with you, checks the idea and the plan, and waits for your decision before writing code.
---

An agent that is not asked decides on its own, and you learn it from the finished code. Apex reads your project documents first; see [Say what your project is for](/docs/say-what-your-project-is-for/). No branch is made and no code is written until you say `execute`.

Start the talk in the agent's chat:

```text
/apex:discuss
```

## It reads before it asks

Up to four agents read first and give you a short summary: what was checked, what was not, where documents and code disagree, and what is open.

## You choose the size

After reading, Apex asks one question: how big is this work? It lists the applicable sizes, explains what each means, and recommends one with its reasoning. You make the call.

| Size | When it fits | What happens |
|---|---|---|
| Plain Claude | One session can handle it without a plan | Done right away, with no plan, no pre-mortem, and no builder team |
| A heal | Something is broken or untidy | Gets its own folder with a short plan; see [Fix something small](/docs/fix-something-small/) |
| This phase | Fits in a single plan | The discussion continues |
| This phase, with parts | Fits in one plan, and you want to review it piece by piece | The discussion continues, and the planner splits the parts later |
| Several phases | The path is clear, and it takes more than one session | Each phase gets a folder stating the question it answers; the discussion continues with the first |
| A milestone | Too large to plan yet | Creates a version with a map of what is known and what is still open; see [From idea to merge](/docs/from-idea-to-merge/) |

When the path is already clear and short, Apex shows only the first four options.

During a discussion, the phase folder already exists by the time you are asked, because the initial reading needed somewhere to write. If you pick plain Claude or a heal, that folder is deleted. If the phase had already gone through checks and returned to discussion, its folder stays and is marked as cancelled.

You can run this sizing step on its own at any time with `/apex:wayfinder`; see [Skills](/docs/skills/). Outside a discussion, no folder exists beforehand, and Apex creates one only for the size you pick.

## What it asks

The session asks about direction, taste, and scope, where two answers are fine and only you can know. It looks up what the code tells without listing it. Technical details and choices with a clearly better side it decides by itself, listing each as an *assumption*. If your reason looks weak or goes against an earlier decision, it says so and does what you decide.

## Your decisions, written down

Decisions go into `context.md` in your words with what you turned down. "Owner" is you.

`context.md`

```markdown
## Decisions
- One address per customer, not a list. Owner: "one is enough for now". Rejected: several addresses with a default one.
- The customer ticks a box to save it; nothing is saved without it. Owner: "b, ask them". Rejected: saving it silently after the first order.

## Assumptions
- An address without a street, a town or a postcode is refused.
```

## A screen: choose by looking

For a screen, an agent draws 2 to 5 variants as web pages with your colors and text, and you pick by letter. It finishes your pick with its states at your project's screen widths, two by default. Only your yes settles it for the builders. An unsettled screen holds `premortem` back unless you want no drawing.

## Checking the idea and the plan

Close the talk and start checks and planning without you:

```text
/apex:premortem
```

Apex never starts this for you. First, a *pre-mortem* assumes the work failed and asks whether intent was misread, something was invented, the size fits, and it is worth doing now. Beside it, an agent checks each claim about the code; a false or unproven claim stops the work and proposes returning to the talk.

Next, the planner writes tasks with their files, tests, and what counts as done. A *post-mortem* checks whether the plan builds what you asked, each test can fail, anything unasked slipped in, and it is safe. Both checks run before code ("post" means after the plan), and a small plan skips the post-mortem.

In `shop`, the pre-mortem sees that nothing covers orders already placed, so the plan adds a task where an order keeps its copy. When a check proposes going back, it says why: answer that, then run the command again.

### Small, normal, and big plans

This is a different size from the one you chose above. The pre-mortem assigns every plan the smallest tag that fits what you asked for:

| Tag | Tasks in one plan |
|---|---|
| `small` | up to 4 |
| `normal` | up to 6 |
| `big` | up to 8 |

A plan with more tasks than its tag allows must explain why.

The tag controls two things:

- **Whether the plan gets a post-mortem.** A small plan skips the post-mortem, and the planner itself decides whether the change needs a safety review.
- **Which model works on it.** In [Settings](/docs/settings/), each role can use different models for small, normal, and big work. The plan's tag applies to repair agents and to the reviewers of the finished change. The agent that sorts findings and the agents that walk through screens use a fixed size regardless of the plan's tag.

Each task also gets its own difficulty tag, which selects the model for its builder.

You can still request a post-mortem for a small plan by asking at the stop.

## At the stop

See [Your first piece of work](/docs/your-first-piece-of-work/) for the stop and your three reply options. Read first what Apex assumed on its own, what was deferred, and what follows from your answers combined.

Accepting an objection to the plan triggers a replan. Any other change returns to the discussion and repeats the summary, since a correction is not an approval. Next, check whether anything is needed from you before building; see [Steps only you can do](#steps-only-you-can-do).

You can also check how risky the planned change is before building by asking the agent to run:

```sh
apex plan status .apex/milestones/v1/phases/01-customer-address
```

```text
chain: finished (stage postmortem)
premortem: objections, round 1
plan: done, 3 tasks
postmortem: done, round 1
size: normal, 1 part
parcel: medium []: src/address.mjs matches no tag
[...]
```

The `parcel:` line forecasts the severity. If it says `critical`, you will merge the result yourself; see [What the gate lets through](/docs/what-the-gate-lets-through/).

Files that your checks run or read are critical, such as `package.json`, a lock file, or a script referenced by a check. When the plan lists any of them, the line prints `critical [area:gate]: edits what its checks run`.

A rating below critical is not a guarantee, because builders may end up touching other files. Only the gate's verdict on the finished change counts.

`finished` on the first line means the checks are complete and Apex is waiting for your decision.

## Steps only you can do

Sometimes the work requires something no agent can do: a login, a key, a purchase, or approval from someone else. Because agents build uninterrupted, a manual step can never sit in the middle of a part. The planner places it between two parts, and the preceding part ends by waiting for you, naming the step in its report.

Anything required before the first part is listed in `postmortem.md` under "Needs from the owner before executing". Check that file at the stop, because the chat message may not repeat it, and complete those steps before running `/apex:execute`. A small plan has no such file, so the stop message in chat names any required steps instead.

Next: [How agents build it](/docs/how-agents-build-it/).
