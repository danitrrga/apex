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

Nothing moves out of `closed` or `cancelled`. Any further work starts a new phase. If you hit a refused step such as `closed -> discuss is not in data/stages.json`, nothing was written and trying again changes nothing.

## Waves, parts, and heals

Apex groups a plan's tasks into *waves*. Tasks in one wave touch different files and run at the same time. The next wave starts from their joined result.

In `shop`, the phase "customers can save an address" divides into two waves:

| Wave | Task | Files |
|---|---|---|
| 1 | T1 store, read and delete an address | `src/address.mjs`, its test |
| 1 | T2 an order keeps its own copy | `src/order.mjs`, its test |
| 2 | T3 the box at the checkout | `src/checkout.mjs`, its test |

Work you want to review piece by piece is split into *parts*. Parts share one discussion, get one plan each, run one after another on the same branch, and end in a single pull request. In `shop`, those might be `01.1-store-it` and `01.2-show-it`. A part that includes a screen or is marked for your review waits for you, and so does a part that precedes a step only you can do, such as a login; see [Planning with you](/docs/planning-with-you/).

`apex phase list` lists parts under their phase by name, without their own stage:

```text
v1/01-customer-address  -  open
    01.1-store-it
    01.2-show-it
```

To pass a part to a skill, append its number after the phase number, as in `/apex:execute v1 --phase 1.2`.

A *heal* repairs or cleans up without stages; see [Fix something small](/docs/fix-something-small/).

## Milestones

A *milestone* is a product version with a goal that groups related phases. Apex creates the first milestone, `v1`, automatically.

When you finish `v1` and want to start the next version, ask the agent to run:

```sh
apex milestone new
```

That creates `v2` with a `milestone.md` describing its goal and what is in or out of scope. After that, new phases and heals go into `v2`, because Apex always picks the highest version. Phases still open in `v1` stay there and can still be finished if you name them explicitly, such as `/apex:execute v1 --phase 1`. Without a milestone name, skills look for open phases only in the highest version, though a session already working on a `v1` phase still finds it automatically. For work that belongs in the older milestone, specify it directly: "make the phase in v1".

Milestones are never formally closed. Once the last phase in a milestone closes, the session tells you in one line what could come next.

### A milestone as a map

Some ideas are too large to plan upfront: you know the destination, while most of the path is still unclear. When you choose "a milestone" as the size for such an idea, `milestone.md` serves as a map:

- **Goal**: where you want to end up.
- **Scope**: what is included and what is out of bounds.
- **Notes**: useful context and how you want to work.
- **Decisions so far**: one line for each settled phase.
- **Not yet specified**: the open territory you know is coming but cannot yet phrase as a concrete question.

Each phase resolves one open question on the map, and each discussion settles one phase. As each question is answered, the remaining path becomes clear enough to define the next phases.

## Decisions that outlive the work

Most decisions matter only while a phase is being built and stay in its `context.md`. A few apply across the whole project. When a phase closes, the session reviews your decisions and records one in `.apex/adr/` if all three criteria hold: it would be hard to reverse, a future reader would wonder why it was made, and it involved a real trade-off where something was given up.

Often no decision qualifies, and the session notes that in one line. In `shop`, "one address per customer, not a list" qualifies: it shapes how addresses are stored, and someone will eventually ask why.

Every later discussion reads these files. If you propose something that conflicts with one of them, Apex cites that decision and asks you to confirm. You can still change your mind.

## Several projects, one Apex

### A repository with several projects in it

When one repository holds multiple projects, such as a web shop and an app, each can keep its own documents as a *subproject*. Tell the session which subproject you mean, and it creates the phase there. Creating the first phase of a subproject initializes it:

```sh
apex phase new opening-hours --subproject web
```

Its documents live in `.apex/subprojects/web/`, with their own milestones and phase numbers. Because `apex phase list` shows only the main project, ask for the subproject by name:

```sh
apex phase list --subproject web
```

```text
v1/01-opening-hours  -  open
```

A session working on a phase of `web` creates its next phase there as well.

### A folder with several repositories in it

Your code may also span several git repositories inside one parent folder, such as a shop and its plugins. Put `.apex/` and the Apex settings in the outer folder (which must also be a git repository), and list the inner repositories under `project.repos`; see [Settings](/docs/settings/).

Each part of a phase targets one repository. When a phase spans two repositories, it splits into two parts, and each repository gets a branch with the same name, its own worktree folder, its own checks, and its own pull request.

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

The session commits the phase documents, saving the `.md` and `.tsv` files, the pages in `demo/` and the drawings and pictures in `board/`. Everything else in `.apex/` stays local to this computer: `research/close-record.json` (the review record), `research/cost.json`, and the screenshots and findings in `ui-walk/`. With GitHub, the review record is also posted as a comment on the pull request.

You can read any of these files. If you edit by hand, edit only your project documents in `project.md` and `durable/` (see [Say what your project is for](/docs/say-what-your-project-is-for/)), or a line under Decisions or Assumptions in `context.md` while the discussion is still open.
