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

After reading, Apex asks one question: how big is this? It lists the sizes that are possible, says what each one means, and recommends one with its reason. You decide.

| Size | When it fits | What happens |
|---|---|---|
| Plain Claude | One session can do it without a plan | The work is done now. There is no plan, no pre-mortem, and no team of builders |
| A heal | Something is broken or untidy | It gets a folder of its own with a short plan; see [Fix something small](/docs/fix-something-small/) |
| This phase | One plan can hold it | The talk goes on |
| This phase, with parts | One plan holds it, and you want to see it piece by piece | The talk goes on. The planner cuts the parts later |
| Several phases | The way is clear, and it is more than one session can hold | Each phase gets a folder with the question it has to answer. The talk goes on with the first |
| A milestone | It is so big that nobody can plan it yet | A new version with a map of what is known and what is open; see [From idea to merge](/docs/from-idea-to-merge/) |

When the way is already clear and short, you see only the first four.

During a talk, the folder of a phase exists by the time you are asked, because the reading needed a place. If you choose plain Claude or a heal, that folder is deleted again. When the phase had been checked before and came back to the talk, its folder stays and is marked as cancelled.

You can ask for this question at any time with `/apex:wayfinder`; see [Skills](/docs/skills/). Outside a talk there is no folder yet, and one is made only for the size you choose.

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

This is another size than the one you chose above. The pre-mortem gives every plan a tag, the smallest that can hold what you asked for:

| Tag | Tasks in one plan |
|---|---|
| `small` | up to 4 |
| `normal` | up to 6 |
| `big` | up to 8 |

A plan with more tasks than its tag allows has to say why.

The tag decides two things:

- **Whether the plan is checked.** A small plan has no post-mortem. The planner itself then says whether the change needs a safety review.
- **Which model works on it.** In [Settings](/docs/settings/), each role can have a different model for small, normal, and big work. The tag of the plan counts for the agents that repair and for the reviewers of the finished change. The agent that sorts the findings and the agents that walk through screens have a fixed size, whatever the plan says.

Each task has a tag of its own as well, for how hard it is, and that one picks the model of its builder.

You can ask for the post-mortem of a small plan as well: say so at the stop.

## At the stop

See [Your first piece of work](/docs/your-first-piece-of-work/) for the stop and your three answers. Read first what was assumed without you, what was left for later, and what follows from your answers together.

An accepted objection to the plan plans it again. Any other change returns to the talk and repeats the summary, since a correction is not a yes. Then look whether something is needed from you before the build; see [Steps only you can do](#steps-only-you-can-do).

You can also ask now how risky the planned change is. Let the agent run this:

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

The line `parcel:` holds a forecast of the severity. If it says `critical`, you will merge the result yourself; see [What the gate lets through](/docs/what-the-gate-lets-through/).

If it says less, that is not a promise. The forecast leaves out one rule: files that your checks run or read are critical, such as `package.json`, a lock file, or the script behind a check. When the plan lists one of them, count on `critical`, whatever this line says. The builders may also touch other files in the end. What the gate says about the finished change counts.

`finished` in the first line means that the checks are done and Apex waits for you.

## Steps only you can do

Sometimes the work needs something that no agent can do: a login, a key, a purchase, or an approval from somebody else. Agents build without a break, so such a step can never stand in the middle of a part. The planner puts it between two parts, and the part before it ends by waiting for you. The report of that part names the step.

What is needed before the first part stands in `postmortem.md`, under the heading "Needs from the owner before executing". Open that file at the stop and look, because the message in the chat may not repeat it. Do what it lists before you type `/apex:execute`. A small plan has no such file, so there the message at the stop names the step.

Next: [How agents build it](/docs/how-agents-build-it/).
