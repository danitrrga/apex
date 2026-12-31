# The data behind the sidebar: one shape, version 1

Settled between this phase, the factory phase of Plasma (v2/07) and a council on 2026-12-31 ([`council-approach.md`](council-approach.md)). This phase writes the reader in TypeScript, over the files that runs write today. The new loop of the factory phase writes the same files and adds what is missing, so the reader stays. The page is built against [`panel-sample.json`](panel-sample.json), whose names are invented. Where the code is today: [`context-whole-project.md`](context-whole-project.md).

## Rules of the shape

1. `schema` is a whole number. Version 1 was changed once, on 2026-12-31, before anything read it: several projects, and ids that name theirs. From now on a new optional field does not change it. A field that goes away or changes its meaning does. A page that meets a higher number says that Apex is newer than the sidebar, and draws nothing else.
2. A value that is not known is `null`, never 0 and never a guess. The page then leaves its place out.
3. States and reasons are codes. The page has the words.
4. The text of a question is never in it. The owner decided so: the chat has it.
5. Times are whole seconds since 1970, in UTC. Money is US dollars at the public API price.
6. `kind`, `code` and `reason` are open lists. For a `reason` the page does not know it shows the state alone, and an event with a `code` it does not know it leaves out. Kinds today are `phase` and `heal`. A page skips a kind it does not know, so the threads of the factory can come in later as rows and items of their own, with the same `parts`, `steps` and `agents`.
7. Reading writes nothing, fetches nothing from a remote and finishes in under one second for a phase of 200 agents. What needs GitHub or the transcripts may be up to 30 seconds old.
8. The path of a worktree stays in the plugin's worker, which finds Orca's workspace by it. It is not in the shape, and neither is a home path or a name of a person. The reader gives such places beside the picture (`places`).

## What is in it

This is `orca/src/reader/shape.ts`, word for word. A value that can be unknown says `| null`.

```ts
export const SCHEMA = 1
export type Time = number // whole seconds since 1970, UTC. A day without an hour is its noon, UTC
export type Source = 'orca' | 'runs' | 'github' | 'git' // orca agent list and read; apex wave list; gh; git

export type Picture = {
  schema: number
  at: Time
  projects: { id: string; name: string }[]
  view: string | null // the item of the workspace that asked
  active: string[] // items
  milestones: Milestone[]
  items: Record<string, Item> // those of `active`, `view`, and what was asked for
  silent: Partial<Record<Source, { at: Time | null }>> // who did not answer, and when it last did
}
export type Milestone = { id: string; project: string; num: string; name: string | null; current: boolean; rows: Row[] }
export type Row = {
  id: string; project: string; kind: 'phase' | 'heal'; num: string; name: string
  state: 'todo' | 'active' | 'done' | 'cancelled'
  closed: Time | null; usd: number | null
  pieces: number // how many of its parts have a run on this PC; 0: there is nothing to open
  prs: RowPr[] | null // the merged ones
}
export type RowPr = { number: number; title: string; url: string; merged_at: Time }

export type Item = {
  id: string; project: string; kind: 'phase' | 'heal'; num: string; name: string
  stage: string | null; started: Time | null; ended: Time | null
  lead: Lead; cost: Cost; goals: Goal[]
  commits: number | null; findings: { found: number; fixed: number } | null
  prs: Pr[] | null; parts: Part[]
  events: Event[] // newest first, at most 40
}
export type Lead = {
  session: string | null; model: string | null
  state: 'working' | 'idle' | 'waiting' | 'paused' | 'stopped' | 'done' | null
  since: Time | null
  doing: { step: 'start' | 'wave' | 'gate' | 'review' | 'fix' | 'update'; n: number | null; of: number | null; part: string | null } | null
}
export type By = 'plan' | 'lead' | 'build' | 'review' | 'fix'
export type Cost = { usd: number | null; by: Record<By, number | null>; unpriced: string[] } // unpriced: harnesses
export type Goal = { id: string; text: string; met: boolean | null }
export type Pr = {
  number: number; title: string; url: string; state: 'open' | 'draft' | 'merged'; part: string | null
  merged_at: Time | null; owner_merges: boolean
  since: Time | null // when the gate said that the review is valid; only with owner_merges
  checks: { passed: number; failed: number; total: number } | null // only of an open one
}
export type Part = { num: string | null; name: string | null; state: 'todo' | 'active' | 'done'; steps: Step[] }
export type Step = { kind: 'build' | 'review' | 'fix'; n: number; agents: Agent[] }
export type Agent = {
  id: string; title: string; role: 'build' | 'review' | 'security' | 'check' | 'fix'
  harness: string | null; model: string | null
  state: 'todo' | 'working' | 'asking' | 'stopped' | 'failed' | 'done'
  needs: string[] // ids of agents
  started: Time | null; ended: Time | null; asked: Time | null
  usd: number | null; result: { commits?: number; findings?: number } | null
  beats: Time[] | null // at most 48
}
export type Event = { at: Time; code: Code; part?: string; n?: number; agent?: string; number?: number; stage?: string; ok?: boolean }
export type Code =
  | 'wave-started' | 'wave-ended' | 'review-started' | 'review-ended' | 'fix-started' | 'fix-ended' // part, n
  | 'failed' | 'asked' // part, agent
  | 'stage' // part, stage
  | 'checks' // part, ok
  | 'merged' // number
```

**Ids.** Nobody takes an id apart: a page that needs a number reads `num`, one that needs a project reads `project`.

| Of | Form | Example |
|---|---|---|
| a project | the name in its own `.claude/apex.json`, else the name of its folder; a second one with the same name gets `-2`, in the order of `homes` | `apex` |
| a milestone | `<project>:<milestone>`, in a subproject `<project>:<subproject>/<milestone>`; `num` is what stands after the colon | `apex:v1` |
| a phase or a heal | `<milestone id>/<phase or heal>/<number of its folder>` | `apex:v1/phase/02`, `plasma:v2/heal/07` |
| an agent of a task | `<part>/<unit>`, once in its item | `07.1/T3`, in a heal `33/T1` |
| any other agent | `<part>/<run>/<unit>` | `07.1/<run>/r1-sec` |

`<part>` is the `num` of the part, and the number of the phase where that is `null`.

**What the types do not say**

- **An item** without a run on this PC has its rows, its planned waves, and pull requests. Another row than those in `items` is asked for by its id.
- **A part's** `num` is the number of its folder: `07.2` in a phase, `33` in a heal. A phase without subphases has one part, with `num` and `name` `null`. In a phase with subphases such a part stands last when a run judged the whole phase, and holds that run's reviews and fixes; the page shows the number of the phase for it.
- **The price** of a part is the sum of its agents.
- **Steps:** build steps that have not started are there from the plan. Reviews and fixes appear when they start.
- **`lead.state`:** `waiting` and `idle` as in [`waits-for-you.md`](waits-for-you.md). `stopped` counts as waiting for the owner, and the page has the word "Stopped" for it, as drawn. `paused` is a run that waits for Orca and goes on by itself, as drawn: nothing on disk says that today, so it shows only when the new loop writes it. `done`: the phase is closed.
- **`stopped` of an agent:** ended before its work was done, with its work kept, as a seat that met its usage limit. A unit that was started again counts once. `started` is its first sign of life, since the run moves its own `started` with each question and restart.
- **`silent`** names a source only after it failed or took too long. A value that rests on a source which has not answered yet is `null`, and the source is not in `silent`.

Optional fields that come when the new loop writes them: `reason` of the lead and of an agent, `cost.series` (the price over time), `accepted` of a goal. Until then the page leaves their place out.

## Where each value comes from

"Written" is on disk today. "Worked out" can be computed from what is on disk. "Missing" is written by nobody.

| On the screen | Field | Today |
|---|---|---|
| The milestones and their phases | `milestones[].rows` | Written, in each project of `homes`: the folders and `audit.tsv`. `apex phase list --json` has them, but it may pull shared documents first (rule 7) |
| Name of a milestone | `milestones[].name` | Written, when the title of `milestone.md` is filled in. In v1 of Apex it is still the empty template: `null` |
| Day a phase or a heal was closed | `rows[].closed` | Written: the `stage` rows of `audit.tsv` for a phase, the `Closed:` line of `status.md` for a heal. A heal that was given up has the same line, so it is `done` and never `cancelled` |
| Price of a finished phase | `rows[].usd` | Written in `research/cost.json` after a close: that of the phase, else the sum of its parts when each part with a run has one. A file that says something was not read (`unread`) counts as none. 18 files in Plasma; the clean-up has them for 16 of its 24 pieces, so its row shows no price and its opened page does. Most older phases show none |
| Phases at work, also from the main checkout | `active`, `view` | Worked out: live runs, a pull request that is the owner's, and the chat that leads an open phase and is in Orca's list. Nothing joins them yet (issue 135). Which chat leads: the run names it, or a newer note of `apex stage` ([`waits-for-you.md`](waits-for-you.md)). That note also gives the transcript, and so `lead.model` and its price |
| State of the orchestrator, and since when | `lead.state`, `lead.since` | Worked out, by [`waits-for-you.md`](waits-for-you.md), from `orca agent list`, the stage and the runs. Since: `updatedAt` of an idle chat, `ask_since` of a question. While a chat works Orca gives no start: `null` |
| "07.2 has a question" | an agent with `state: asking`, `asked` | Written: `asking` and `ask_since` of the worker in the run's `state.json`, and not in `apex wave list --json`. Only a run with an orchestrator writes them, and only for a question that a worker asked. A usage limit or an error that Orca reports is not one |
| What it runs now | `lead.doing` | Written: `step` of the run, and its waves |
| Why it stopped | `reason`, optional | **Missing as a code.** Today it is a sentence in `result.why` or in Orca's message |
| Agents done, of all, and the waves | counted from `steps` | Written: the tasks and waves of each subphase's own `plan.md` before a run (the phase's plan has only one task for each subphase), and `args.waves` and the workers of all runs of the phase in their `state.json` during and after it. The runs lie in the repository where they were built, so every repository Orca knows is looked at, and `part_dir` tells which are this phase's, or else the branch, for a run in the project's own repository. On another machine there are only the planned waves. A fixer has no wave: it is a step of its own. The panel sends only the newest run today |
| Title of a task | `agents[].title` | **Missing as a field.** Plans carry it as a heading (`### T1: title`) that no check asks for. The plan form should have `title` |
| What a task waits for | `needs[]` | Written in the plan (`depends_on`) |
| Role, harness, model, start | as named | Written in the run's `state.json`. Before the start: the model that `.claude/apex.json` gives an executor of that size |
| When an agent ended | `ended` | **Missing.** The loop knows it and does not write it |
| Commits and findings of an agent | `result` | Written in its last line (`commits=3`, `findings=2`). Better as numbers |
| Price of an agent, by kind of work, and over time | `usd`, `cost.by`, later `cost.series` | Worked out from the transcripts of Claude Code. The first two exist in `cost.py`, the third does not. Agents on another harness have none: `null`, and `unpriced` names it. Orca gives the folder of a removed worktree to a later one, so only the calls made while the agent's run was at work count |
| The dots of the clock | `beats[]` | Worked out from the transcripts of Claude Code. `null` for another harness, which is then a plain line. Grouped by the reader into at most 48 steps of time for each agent, since Orca takes at most 256 KiB in one push |
| Goals, and which are met | `goals[]` | Written: `criteria` of the phase's own `plan.md`. `text` is the whole text, the page shortens it. `met` comes only from the findings of a closing run whose `part_dir` is the phase's folder (`runs/<R>/*-findings.json`, on this machine only). A part's run uses the same ids (`C1`) for goals of its own, so it never fills them. Everywhere else `null`: the page then shows the number and no mark |
| Commits, findings | `commits`, `findings` | Worked out: git counts the commits on the branches of the runs that are not on the default branch yet, without merges, so after the merge it is `null`. The findings as `findings_cost` in `cost.py` counts them |
| Checks and pull requests | `prs[]` | GitHub, by the name of the branch. Merged ones are not read today. Branches from before the rename begin with `fwx/`, later ones with `apex/`: both are read. The name counts only in the project's own repository; in another one a branch belongs to the item whose run names it. Of the five older phases without a run on this machine only one has such a branch: the others have no pull request, and the page leaves the place out |
| Repairs of a heal | `prs[]` of its row | Worked out from the branch name (`apex/vN-heal-NN-...`), which finds one heal of 16. The others need the line `Pull requests: 554, 555, danitrrga/apex#71` in `status.md` ([`heal-pull-requests.md`](heal-pull-requests.md)); a number with a repository is read from that one. `prs` is `null` until GitHub has answered once. In the sample one heal has them and the others have none |
| What happened | `events[]` | Written in `audit.tsv`, with times. The events of a run are text without a time, so until the new loop writes codes only what has a time of its own is shown: when a step began and ended, a failure, a question that is still open, a merge. The time of a question that was answered is not kept |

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
