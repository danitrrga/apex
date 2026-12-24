---
title: From idea to merge
description: The stages a piece of work goes through in Apex, how tasks split into waves and parts, and where Apex writes its files.
---

A wrong idea is cheapest to catch while you are still talking and most expensive once it is in code. Because of that, Apex puts up to three checks before the first line of code is written.

One piece of work is a *phase*. A phase runs from your first talk with the agent to one pull request, or one finished branch without GitHub. You do not have to learn the stages to use Apex, though they help you read `apex phase list` and see which command comes next.

## The stages

A file fixes the order of stages rather than a model deciding on the fly.

| Stage | What it is for | Who works | What it leaves |
|---|---|---|---|
| `discuss` | Find out what you want | You and the session; agents read for it | `context.md`, `research/`, `demo/` |
| `premortem` | Find why the idea would fail | A pre-mortem agent; another checks claims about the code | `premortem.md` |
| `planning` | Write tasks, each with a test except screens | The planner | `plan.md` |
| `postmortem` | Find why the plan would fail | A post-mortem agent | `postmortem.md` |
| `executing` | Build the code | One agent per task | Commits on the phase's branch |
| `reviewing` | Tests have passed and the report is prepared | The session | A row in the log |
| `phase-review` | Report the result; you look when it has a screen, when you asked to see it, or when the plan marks it for your look | The session, you | A report in the chat |
| `closed` | Reviewed where the change requires it, and put on record | Reviewers | The pull request (without GitHub, a branch) |

After the plan comes *the stop*, where the phase waits for your decision. A small plan has no check of its own, and still reaches the stop. The stop is not a stage. See [Planning with you](/docs/planning-with-you/) for the first four stages and [How agents build it](/docs/how-agents-build-it/) for building.

Other agents do not review the code during `reviewing` or `phase-review`. That review runs once over the whole phase as it closes; see [How reviews work](/docs/how-reviews-work/). Reaching `closed` does not merge the pull request. See [What the gate lets through](/docs/what-the-gate-lets-through/) for who may merge it.

## Ways back

A phase can return to `discuss` from `premortem`, `planning`, `postmortem`, or `phase-review`. You can ask for a new plan from `postmortem` or `phase-review`, or go back from `phase-review` to `executing` for a correction after you inspect the result.

Nothing moves out of `closed` or `cancelled`. Any further work starts a new phase. If you hit a refused step such as `closed -> discuss is not in data/stages.json (session)`, nothing was written and trying again changes nothing.

## Waves, parts, and heals

Apex groups a plan's tasks into *waves*. Tasks in one wave touch different files and run at the same time. The next wave starts from their joined result.

In `shop`, the phase "customers can save an address" divides into two waves:

| Wave | Task | Files |
|---|---|---|
| 1 | T1 store, read and delete an address | `src/address.mjs`, its test |
| 1 | T2 an order keeps its own copy | `src/order.mjs`, its test |
| 2 | T3 the box at the checkout | `src/checkout.mjs`, its test |

Work you want to look at piece by piece is cut into *parts*. Parts share one talk, get one plan each, run one after another on the same branch, and end in one pull request. In `shop`, they could be `01.1-store-it` and `01.2-show-it`. A part with a screen, or one marked for your look, waits for you. So does a part that comes before a step only you can do, such as a login; see [Planning with you](/docs/planning-with-you/).

`apex phase list` shows the parts below their phase, by name and without a stage of their own:

```text
v1/01-customer-address  -  open
    01.1-store-it
    01.2-show-it
```

To name a part to a skill, put its number behind the one of the phase, as in `/apex:execute v1 --phase 1.2`.

A *heal* repairs or cleans up without stages; see [Fix something small](/docs/fix-something-small/).

## Milestones

A *milestone* is a version of the product with a goal, and it holds the phases inside it. Apex creates the first one, `v1`, by itself.

When you are done with `v1` and want to begin the next version, ask the agent to run this:

```sh
apex milestone new
```

It makes `v2` with a `milestone.md` for its goal and for what is in and out. From then on, new phases and heals go into `v2`, because Apex always takes the highest version. Phases that are still open in `v1` stay there and can be finished, as long as you name them: `/apex:execute v1 --phase 1`. Without a name, the skills look for open phases only in the highest version. A session that already works on the `v1` phase still finds it by itself. For work that belongs into the older one, name it: "make the phase in v1".

Nothing closes a milestone. When its last phase is closed, the session tells you in one line what could come next.

### A milestone as a map

Some ideas are too big to plan. You know where you want to go, and most of the way is still fog. When you choose the size "a milestone" for such an idea, `milestone.md` becomes a map:

- **Goal** is where you want to arrive.
- **Scope** says what belongs to it and what does not.
- **Notes** hold what is good to know and how you want to work.
- **Decisions so far** has one line for each phase that is settled.
- **Not yet specified** is the fog: what you know is coming and cannot put into a clear question yet.

Each phase answers one question of the map, and one talk settles one phase. With every answer some of the fog lifts, and the next phases can be made.

## Decisions that outlive the work

Most decisions matter only while the phase is built, and they stay in its `context.md`. A few hold for the whole project. When a phase closes, the session looks through your decisions and copies one into `.apex/adr/` if three things are true at once: it would be hard to take back, a later reader would wonder why, and there was a real choice with something given up for it.

Often none qualifies, and the session says so in one line. In `shop`, "one address per customer, not a list" does: it shapes how addresses are stored, and somebody will ask.

Every later talk reads these files. If you say something that goes against one of them, Apex names the decision and asks again. You can still change your mind.

## Several projects, one Apex

### A repository with several projects in it

When a repository holds, for example, a web shop and an app, each can have documents of its own. Apex calls that a *subproject*. Tell the session which one you mean, and it makes the phase there. The first phase of a subproject creates it:

```sh
apex phase new opening-hours --subproject web
```

Its documents are in `.apex/subprojects/web/`, with milestones and numbers of their own. `apex phase list` shows only the work of the main project, so ask for the other one by name:

```sh
apex phase list --subproject web
```

```text
v1/01-opening-hours  -  open
```

A session that works on a phase of `web` makes its next phase there as well.

### A folder with several repositories in it

Your code may also live in several git repositories inside one folder, such as a shop and its plugins. Then `.apex/` and the settings are in the outer folder, which has to be a git repository too, and you list the inner ones in the `project.repos` setting; see [Settings](/docs/settings/).

A part of a phase works in one repository. When a phase needs two, it has two parts, and each repository gets a branch with the same name, a folder, checks, and a pull request of its own.

## Where it is written

Apex keeps its documents inside `.apex/` in your repository:

```text
.apex/
  project.md                               what the project is; read at every start
  durable/                                 for whom it is, what it is worth, what it never gives up
  adr/0001-one-address.md                  a decision that outlives the work. Few
  milestones/v1/
    milestone.md                           goal of this version, what is in and out
    phases/01-customer-address/
      context.md                           what you want, your decisions in your words, what was assumed
      research/                            what the researchers found
      demo/                                drawn screens; demo/settled/ holds the ones you agreed to
      premortem.md  plan.md  postmortem.md
      audit.tsv                            the log: each stage, test run and try
    heal/01-wrong-total/                   a repair: plan.md, status.md
```

The session commits the documents of the work. It saves the `.md` and `.tsv` files and the pages in `demo/`. Everything else in `.apex/` stays on this computer: `research/close-record.json`, which is the record of the review, `research/cost.json`, and the pictures and findings in `ui-walk/`. With GitHub, the record is also a comment on the pull request.

You can read any of these files. By hand, edit only your project documents in `project.md` and `durable/` (see [Say what your project is for](/docs/say-what-your-project-is-for/)), or a line under Decisions or Assumptions in `context.md` while the talk is going on.
