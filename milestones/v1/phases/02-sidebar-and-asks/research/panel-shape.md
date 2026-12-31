# The data behind the sidebar: one shape, version 1

Settled between this phase, the factory phase of Plasma (v2/07) and a council on 2026-12-31 ([`council-approach.md`](council-approach.md)). This phase writes the reader in TypeScript, over the files that runs write today. The new loop of the factory phase writes the same files and adds what is missing, so the reader stays. The page is built against [`panel-sample.json`](panel-sample.json), whose names are invented. Where the code is today: [`context-whole-project.md`](context-whole-project.md).

## Rules of the shape

1. `schema` is a whole number. A new optional field does not change it. A field that goes away or changes its meaning does. A page that meets a higher number says that Apex is newer than the sidebar, and draws nothing else.
2. A value that is not known is `null`, never 0 and never a guess. The page then leaves its place out.
3. States and reasons are codes. The page has the words.
4. The text of a question is never in it. The owner decided so: the chat has it.
5. Times are whole seconds since 1970, in UTC. Money is US dollars at the public API price.
6. `kind` and `reason` are open lists. For a `reason` the page does not know it shows the state alone. Kinds today are `phase` and `heal`. A page skips a kind it does not know, so the threads of the factory can come in later as rows and items of their own, with the same `parts`, `steps` and `agents`.
7. Reading writes nothing, fetches nothing from a remote and finishes in under one second for a phase of 200 agents. What needs GitHub or the transcripts may be up to 30 seconds old.
8. The path of a worktree stays in the plugin's worker, which finds Orca's workspace by it. It is not in the shape, and neither is a home path or a name of a person.

## What is in it

- **Top**: `schema`, `at`, `project`, `view` (the item of the workspace that asked, or `null`), `active` (every item with a live run or a chat bound to it), `milestones`, `items`.
- **`milestones[]`**: `id`, `name` or `null`, `current`, `rows[]`. A row is `id`, `kind`, `num`, `name`, `state` (`todo`, `active`, `done`, `cancelled`), `closed`, `usd`, `prs[]` (`number`, `title`, `url`, `merged_at`).
- **`items{}`**: the full data of each item in `active`, and of `view`. Another row is asked for by its id when a person clicks it. An item without a run on this machine has its rows and pull requests, and its `steps` are empty.
- **An item**: `id`, `kind`, `num`, `name`, `stage`, `started`, `ended`, `lead`, `cost`, `goals[]` (`id`, `text`, `met`), `commits`, `findings` (`found`, `fixed`), `prs[]`, `parts[]`, `events[]`.
- **`lead`**: `session`, `model`, `state` (`working`, `idle`, `waiting`, `paused`, `stopped`, `done`, or `null` when it is not known), `since`, `doing` (`step`, `n`, `of`, `part`). `waiting` and `idle` as in [`waits-for-you.md`](waits-for-you.md). `paused` is a run that waits for Orca and goes on by itself, as drawn: nothing on disk says that today, so it shows only when the new loop writes it. `stopped`: the newest run ended `failed` or `needs-owner`, or it is `active` in its file and its process is gone, and the chat is idle; it counts as waiting for the owner, and the page has the word "Stopped" for it, as drawn. `done`: the phase is closed.
- **`cost`**: `usd`, `by` (`plan`, `lead`, `build`, `review`, `fix`), `unpriced` (the harnesses that worked and have no price).
- **`prs[]`** of an item: `number`, `title`, `url`, `state`, `part`, `merged_at`, `owner_merges`, `checks` (`passed`, `failed`, `total`).
- **`parts[]`**: `num`, `name`, `state`, `steps[]`. A phase without subphases has one part, and its `num` is `null`. The price of a part is the sum of its agents.
- **`steps[]`**: `kind` (`build`, `review`, `fix`), `n`, `agents[]`. Build steps that have not started are there from the plan. Reviews and fixes appear when they start.
- **An agent**: `id`, `title`, `role` (`build`, `review`, `security`, `check`, `fix`), `harness`, `model`, `state` (`todo`, `working`, `asking`, `stopped`, `failed`, `done`; stopped means ended on purpose with its work kept), `needs[]`, `started`, `ended`, `asked`, `usd`, `result` (`commits` or `findings`), `beats[]`. A unit that was started again counts once. `started` is its first sign of life, since the run moves its own `started` with each question and restart.
- **`events[]`**: `at`, `code`, and what the code needs (`part`, `n`, `agent`, `number`). Newest first, at most 40.

Optional fields that come when the new loop writes them: `reason` of the lead and of an agent, `cost.series` (the price over time), `accepted` of a goal. Until then the page leaves their place out.

## Where each value comes from

"Written" is on disk today. "Worked out" can be computed from what is on disk. "Missing" is written by nobody.

| On the screen | Field | Today |
|---|---|---|
| The milestones and their phases | `milestones[].rows` | Written: the folders and `audit.tsv`. `apex phase list --json` has them, but it may pull shared documents first (rule 7) |
| Name of a milestone | `milestones[].name` | Written, when the title of `milestone.md` is filled in. In v1 of Apex it is still the empty template: `null` |
| Day a phase or a heal was closed | `rows[].closed` | Written: the `stage` rows of `audit.tsv` for a phase, the `Closed:` line of `status.md` for a heal. A heal that was given up has the same line, so it is `done` and never `cancelled` |
| Price of a finished phase | `rows[].usd` | Written in `research/cost.json` of the phase or of its parts after a close: 18 files in Plasma, most of them in the parts of one heal. Most older phases show no price |
| Phases at work, also from the main checkout | `active`, `view` | Worked out: live runs, and the files of the sessions bound to a phase. Nothing joins them yet (issue 135). Which chat leads: the run names it, or a newer note of `apex stage` ([`waits-for-you.md`](waits-for-you.md)). That note also gives the transcript, and so `lead.model` and its price |
| State of the orchestrator, and since when | `lead.state`, `lead.since` | Worked out, by [`waits-for-you.md`](waits-for-you.md), from `orca agent list`, the stage and the runs. Since: `updatedAt` of an idle chat, `ask_since` of a question. While a chat works Orca gives no start: `null` |
| "07.2 has a question" | an agent with `state: asking`, `asked` | Written: `asking` and `ask_since` of the worker in the run's `state.json`, and not in `apex wave list --json`. Only a run with an orchestrator writes them, and only for a question that a worker asked. A usage limit or an error that Orca reports is not one |
| What it runs now | `lead.doing` | Written: `step` of the run, and its waves |
| Why it stopped | `reason`, optional | **Missing as a code.** Today it is a sentence in `result.why` or in Orca's message |
| Agents done, of all, and the waves | counted from `steps` | Written: the tasks and waves of each subphase's own `plan.md` before a run (the phase's plan has only one task for each subphase), and `args.waves` and the workers of all runs of the phase in their `state.json` during and after it. The runs lie in the repository where they were built, so every repository Orca knows is looked at, and `part_dir` tells which are this phase's, or else the branch, for a run in the project's own repository. On another machine there are only the planned waves. A fixer has no wave: it is a step of its own. The panel sends only the newest run today |
| Title of a task | `agents[].title` | **Missing as a field.** Plans carry it as a heading (`### T1: title`) that no check asks for. The plan form should have `title` |
| What a task waits for | `needs[]` | Written in the plan (`depends_on`) |
| Role, harness, model, start | as named | Written in the run's `state.json` |
| When an agent ended | `ended` | **Missing.** The loop knows it and does not write it |
| Commits and findings of an agent | `result` | Written in its last line (`commits=3`, `findings=2`). Better as numbers |
| Price of an agent, by kind of work, and over time | `usd`, `cost.by`, later `cost.series` | Worked out from the transcripts of Claude Code. The first two exist in `cost.py`, the third does not. Agents on another harness have none: `null`, and `unpriced` names it |
| The dots of the clock | `beats[]` | Worked out from the transcripts of Claude Code. `null` for another harness, which is then a plain line. Grouped by the reader into at most 48 steps of time for each agent, since Orca takes at most 256 KiB in one push |
| Goals, and which are met | `goals[]` | Written: `criteria` of the phase's own `plan.md`. `text` is the whole text, the page shortens it. `met` comes only from the findings of a closing run whose `part_dir` is the phase's folder (`runs/<R>/*-findings.json`, on this machine only). A part's run uses the same ids (`C1`) for goals of its own, so it never fills them. Everywhere else `null`: the page then shows the number and no mark |
| Commits, findings | `commits`, `findings` | Worked out: git, and the findings files of the runs |
| Checks and pull requests | `prs[]` | GitHub, by the name of the branch. Merged ones are not read today. Branches from before the rename begin with `fwx/`, later ones with `apex/`: both are read. Of the five older phases without a run on this machine only one has such a branch: the others have no pull request, and the page leaves the place out |
| Repairs of a heal | `prs[]` of its row | Worked out from the branch name (`apex/vN-heal-NN-...`), which finds one heal of 16. The others need the line `Pull requests: 554, 555, danitrrga/apex#71` in `status.md` ([`heal-pull-requests.md`](heal-pull-requests.md)); a number with a repository is read from that one. In the sample one heal has them and the others have none |
| What happened | `events[]` | Written in `audit.tsv`, with times. The events of a run are text without a time, so until the new loop writes codes only its start, its reports and a question that is still open are shown, from their own times. The time of a question that was answered is not kept |

Three things on the screen come from Orca, live, and are **not** in this shape, because the sidebar hears them itself: the last tool call of an agent in words ("Editing thread.ts"), its last three steps, and the ticks of its last five minutes. They exist only while the sidebar runs, and stay empty after a restart until the next call.

## What nobody writes today, and who will

1. `ended` for each agent, the reasons, and events as codes: the new loop of the factory phase, as optional fields of the same files. Until then `ended` is the time of the agent's report, a reason is not shown, and the events are read from what `audit.tsv` and the run hold.
2. `title` for each task of a plan: an optional field of the plan form, a small change in Python, in this phase. Without it the heading `### T1: title` is read, and without that the id is shown.
3. The pull requests of a heal: a line in the heal skill, in this phase.
4. The price table: one data file for Python and TypeScript, in this phase.
5. Which chat leads a phase before its first run, or after another chat took it over: a note that `apex stage` writes, in this phase.

## Left out of the drawings, because nobody can know it

- When a usage limit ends.
- How long a rollback takes, in the consent window.
- A price for the work of Gemini and other harnesses.
- Whether a question is for the owner or for the orchestrator, before the orchestrator has read it. So the line says that a subphase has a question, and it becomes "Waits for you" when the orchestrator's turn is ended while the question is still open.
