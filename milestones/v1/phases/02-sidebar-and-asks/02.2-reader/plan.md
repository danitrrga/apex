---
{
  "size": {"tag": "normal", "parts": 1, "agents": 4},
  "criteria": [
    {"id": "C1", "text": "For a real phase the reader says the same as the files, git and GitHub: names, states, waves, agents done, start times, since when something waits, commits, findings, goals, checks, pull requests, and the price of Claude's work. What is not known is empty, and no number is made up.", "measure": "`node orca/src/reader/main.ts` on four real items: `plasma:v2/phase/07`, the clean-up `plasma:v2/heal/07` (24 pieces with a run here), a phase without subphases, and an older phase with no run here. The lead lays each beside `apex panel`, `apex wave list --json`, `apex wave cost` and `gh pr list`, and names each difference in the report. The price is within one cent of `apex wave cost`: the workers as it says them in each repository that holds runs, the chat as it says it in the repository of the documents, typed without `CLAUDE_CODE_SESSION_ID`. Until 02.4 is merged this holds only for an item none of whose worktrees served another part too: there `apex wave cost` counts both (danitrrga/apex issue 143), and the reader's number is the right one. The clean-up is such an item."},
    {"id": "C2", "text": "It is fast enough to be asked every few seconds, and a slow program never holds it up.", "measure": "Measured first, on 2026-12-31: the 182 run files and all findings of both repositories in 0.2 s, the programs side by side 0.8 to 0.94 s, all pull requests of Plasma 2.8 s. `main.ts --time` prints the time of the second reading of the clean-up (24 pieces, about 210 agents), with the answers of the programs at hand. 1.0 s or more fails. `node orca-ui/test.mjs read` has a program that never comes back, and the second picture is there all the same."},
    {"id": "C3", "text": "TypeScript of the sidebar is checked in every pull request, and a check that looked at nothing is red.", "measure": "The job `Sidebar` in the checks is green on this pull request: types, the bundle against its source, and the tests with their number. `node orca-ui/test.mjs nothing-has-this-name` exits 1."},
    {"id": "C4", "text": "Nothing the owner uses today changes: the old sidebar, `apex panel` and its output.", "measure": "`git diff --stat` of the part names neither `lib/apex/commands/panel.py` nor `orca/src/worker.ts`, `orca/src/model.ts` or `orca/panel/`. `python3 tests/test_panel.py` exits 0."},
    {"id": "C5", "text": "The pull requests of a heal are written in one line that a program can read, by whoever closes the heal.", "measure": "`skills/heal/SKILL.md`, the template, the guide and the website give the same line, and the reader's test reads exactly that line."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 1,
      "type": "feature",
      "wave": 1,
      "files": ["orca/src/reader/shape.ts", "orca/src/reader/inside.ts", "orca/src/reader/sample.json", "orca/src/reader/shape.test.ts", "orca/src/reader/inside.test.ts", "orca-ui/package.json", "orca-ui/package-lock.json", "orca-ui/tsconfig.json", "orca-ui/test.mjs", "orca-ui/build.mjs", ".github/workflows/checks.yml", "orca/orca-plugin.json"],
      "depends_on": [],
      "tests": [
        {"run": "node orca-ui/test.mjs shape", "measures": "that a picture of a newer Apex is refused with a word of its own, and that the sample is a whole picture", "red": "with the number of the shape not looked at: `a picture with schema 2 = drawn, want newer`"},
        {"run": "node orca-ui/test.mjs inside", "measures": "which phase or heal, and which part of it, a folder and a branch name, also under the old name", "red": "with only the new prefix read: `fwx/v1-01-alpha = nothing, want shop:v1/phase/01`; with the number of the piece passed over: `apex/v1-heal-07-33-x = part none, want 33`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T2",
      "part": 1,
      "type": "feature",
      "wave": 2,
      "files": ["orca/src/reader/documents.ts", "orca/src/reader/documents.test.ts", "skills/heal/SKILL.md", "templates/heal/status.md", "docs/agent-guide.md", "apps/webpage/src/content/docs/apex/fix-something-small.md"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "node orca-ui/test.mjs documents", "measures": "what a person sees in the list: each phase and heal with its state and its day, a heal's pull requests also from another repository, the goals, and the waves that are planned", "red": "with a given-up heal read as cancelled: `heal 02 = cancelled, want done`; with the phase's own plan read for the waves: `agents planned in 07.2 = 1, want 8`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T3",
      "part": 1,
      "type": "feature",
      "wave": 2,
      "files": ["orca/src/reader/runs.ts", "orca/src/reader/runs.test.ts"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "node orca-ui/test.mjs runs", "measures": "that the agents of all runs of a phase stand in their subphase and wave, each once, with the state a person would call right", "red": "with only the newest run read: `agents of 07.1 = 2, want 7`; with a second try counted again: `agents of 07.1 = 8, want 7`; with a worker of a dead run taken as asking: `T2 = asking, want failed`; with only the newest findings file read: `goal C1 = not known, want met`"}
      ],
      "size": "big",
      "ui": false
    },
    {
      "id": "T4",
      "part": 1,
      "type": "feature",
      "wave": 2,
      "files": ["orca/src/reader/money.ts", "orca/src/reader/money.test.ts"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "node orca-ui/test.mjs money", "measures": "the dollars of a transcript that grows between two readings, of a folder that Orca gave to two runs, a model without a price, and how many dots an agent gets", "red": "with a message that was written on three lines counted three times: `dollars = 57.6, want 19.2`; with a file read again from its start: `dollars after 10 new lines = 38.4, want 19.4`; with the whole folder counted for each run: `dollars of the second run = 28.8, want 9.6`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T5",
      "part": 1,
      "type": "feature",
      "wave": 2,
      "files": ["orca/src/reader/lead.ts", "orca/src/reader/lead.test.ts", "orca/src/reader/pulls.ts", "orca/src/reader/pulls.test.ts"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "node orca-ui/test.mjs lead", "measures": "the table of `waits-for-you.md`: which facts make the line say waits, idle, stopped, working or nothing", "red": "with every idle chat taken as waiting: `an idle chat with nothing open = waiting, want idle`; with a chat that is not in the list taken as stopped: `a chat Orca does not list = stopped, want nothing`; with the closed phase asked first: `a closed phase with #143 open for the owner = done, want waiting`"},
        {"run": "node orca-ui/test.mjs pulls", "measures": "whose move a pull request is, since when, which phase or part it belongs to, and that a check that was started again counts once", "red": "with the name of a branch believed in every repository: `pull requests of shop:v1/phase/01 = 2, want 1`; with the words of the gate alone: `critical [area:gate]: no review record; owner merges = the owner's, want not yet`; with a green one that nobody armed: `#7 = the owner's, want not theirs`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T6",
      "part": 1,
      "type": "feature",
      "wave": 3,
      "files": ["orca/src/reader/read.ts", "orca/src/reader/read.test.ts", "orca/src/reader/main.ts", "docs/agent-guide.md"],
      "depends_on": ["T2", "T3", "T4", "T5"],
      "tests": [
        {"run": "node orca-ui/test.mjs read", "measures": "one whole picture of two toy projects in a temporary folder, each with a v2 and a 07 in it and one with its runs in the other's repository; the same picture when one of the programs fails or never comes back; and that no text of a chat is in it", "red": "with a run looked for only beside its documents: `agents of 07.1 = 0, want 3`; with ids that leave out the project: `rows called v2/phase/07 = 1, want 2`; with a program that failed taken as an empty answer: `a run whose life is not known = dead, want not known`; with a reading that waits for a program: `the first picture = none, want one`; with the row of `orca agent list` passed on whole: `the picture holds \"last words of the chat\"`"}
      ],
      "size": "big",
      "ui": false,
      "review": "blocking"
    }
  ],
  "security_review": true,
  "not_built": [
    {"what": "The price over time, codes for why something stopped, and accepted goals", "why": "Nobody writes them today. The shape has a place for them, and the new loop of the factory phase brings them."},
    {"what": "A type check of the plugin's worker in the checks", "why": "It needs the types that Orca writes itself, and no runner has Orca. Orca's types in a package would bring it. Until then the lead runs it on this PC."},
    {"what": "A stored copy of what was read, on disk", "why": "One full reading takes well under a second. The memory of the running worker is enough."},
    {"what": "Reading runs of other repositories under the old name of the framework", "why": "The owner's decision in `context.md`: those in the project's own repository are read, the others are not shown."},
    {"what": "How a folder says which project it belongs to", "why": "A small part of its own after 02.3. The reader takes a list of projects from the first day, and 02.3 gives it one."},
    {"what": "The price of the chat that leads a heal", "why": "No file ties a heal to a chat of Claude Code, and `apex wave cost` does not know it either. It stays empty. A note of `apex stage` for heals would bring it."}
  ],
  "later": [
    {"what": "The removal of `apex panel`", "why": "The factory phase measures itself with it. The lead files it as an issue for after the pull request that brings 07.1, 07.3 and 07.4 to master."}
  ]
}
---

## Goal
The new sidebar shows the whole of a phase, and today's program sends only its newest run. This part writes the program that reads everything there is, over the files that runs write today, and puts a check on the sidebar's code for the first time. The owner's sidebar does not change yet.

## Approach
Read `## Rules for every task` in `../plan.md` first. `../research/panel-shape.md` is the contract with the page: its types, its ids, and the source of each field. The rule for the orchestrator's line is `../research/waits-for-you.md`.

This part carries out "This phase writes the reader of the data in TypeScript", the runs in other repositories, the goals, the price and "Waits for you" of the assumptions in `context.md`. It takes in `../research/reader-input.md`.

**Shape of the code.** `orca/src/reader/` holds functions that take folders and facts and give the picture. Two ways were weighed: each function starts the programs it needs, or one place asks all programs and hands the answers in. The second: the slow calls then run side by side, a test needs no fake program, and the factory phase can move the folder without touching Orca.

| File | Task | Gives | May |
|---|---|---|---|
| `shape.ts` | T1 | what goes to the page, and `accept` | nothing outside |
| `inside.ts` | T1 | what stays inside: the types where two tasks meet, the ids, `checkout`, `kept` | read files |
| `documents.ts` | T2 | projects, phases, heals, planned waves, which chat was noted | read files |
| `runs.ts` | T3 | which run belongs where, and the parts of one item | read files |
| `money.ts` | T4 | prices and signs of life | read files |
| `lead.ts`, `pulls.ts` | T5 | the orchestrator's line and the pull requests, from answers it is given | nothing outside |
| `read.ts` | T6 | the whole picture | call `ask`, the one way to a program |
| `main.ts` | T6 | the same on the command line, for looking and for measuring | start the programs |

T2 to T5 import only `shape.ts` and `inside.ts`, never each other, and their tests write the facts by hand. Who needs a type that is not there asks the lead: nobody adds one to `inside.ts` beside T1.

**The meeting place.** `inside.ts`, word for word:

```ts
import type { Agent, Cost, Event, Goal, Item, Lead, Milestone, Part, Picture, Pr, Row, RowPr, Time } from './shape.ts'

export type Program = 'orca' | 'apex' | 'gh' | 'git'
/** Starts a program in a folder and ends it after `ms`. Never throws. */
export type Ask = (program: Program, args: string[], folder: string, ms: number) => Promise<{ ok: boolean; out: string }>

export type Input = {
  homes: string[] // the main checkouts whose documents are read
  roots: string[] // every repository in which runs may lie; the homes count as roots too
  at: string | null // the folder of the workspace in view
  want: string[] // items asked for by id
  now: Time; memory: Memory; ask: Ask
  wait?: boolean // only for main.ts and tests
}
export type Reading = { picture: Picture; places: Places }
export type Places = Record<string, { agents: Record<string, Place>; lead: string | null }> // by item, by agent; lead: Orca's worktreeId
export type Place = { worktree: string | null; repo: string; run: string; report: string | null } // full paths; run is its id

/** Kept by the caller between two readings. Each map has one writer. */
export type Memory = {
  files: Map<string, { size: number; mtime: number; value: unknown }> // kept()
  transcripts: Map<string, { read: number; calls: Map<string, Call> }> // money.ts: bytes read, calls by message id
  answers: Map<string, { asked: Time; open: boolean; at: Time | null; failed: boolean; value: unknown }> // read.ts
}
export type Call = { at: Time; model: string; side: boolean; tokens: Record<'input' | 'output' | 'cache_read' | 'write_5m' | 'write_1h', number> }

export type Home = { id: string; name: string; main: string }
export type Where = { item: string; part: string | null } // part: the num of the shape
export type Whose = (repo: string, branch: string, merged?: Time | null) => Where | null // merged: the newest run that had started by then

// T2: documents(homes, memory): Documents
export type Documents = { milestones: Omit<Milestone, 'rows'>[]; docs: Doc[] }
export type Doc = Pick<Row, 'id' | 'project' | 'kind' | 'num' | 'name' | 'state' | 'closed' | 'usd'> & {
  milestone: string; home: Home
  folder: string // from .apex/ on, with /
  stage: string | null; stageAt: Time | null
  first: Time | null // the first row of audit.tsv
  goals: Goal[]; parts: DocPart[]; events: Event[]
  prs: { repo: string | null; number: number }[] // a heal's line; repo is owner/name, null is its own
  note: { orca: string; claude: string | null; at: Time } | null
  sessions: string[] // of Claude Code, bound to the item or noted
}
export type DocPart = Pick<Part, 'num' | 'name'> & {
  folder: string; stage: string | null; stageAt: Time | null
  waves: { n: number; agents: Agent[] }[] // from the plan, all `todo`
}

// T3: findRuns(homes, roots, docs, alive, memory): { runs: Run[]; whose: Whose }   readItem(doc, runs of the item, now, memory): Built
export type Run = {
  id: string; repo: string; branch: string; item: string; part: string | null
  live: boolean | null // null: its file says active, and nobody has said yet whether it lives
  bad: boolean // its file says failed or needs-owner, or active while it is dead
  orca: string | null // the chat that leads it
  started: Time; last: Time // last: when its state.json was written last
  doing: Lead['doing']
}
export type Built = {
  parts: Part[]; places: Record<string, Place>; work: Work[]
  met: Record<string, boolean>; findings: Item['findings']; events: Event[]
}
export type Work = { agent: string; by: 'build' | 'review' | 'fix'; harness: string; worktree: string | null; from: Time; to: Time }

// T4: money(work, talk, now, memory): Money
export type Talk = { sessions: string[]; from: Time | null; to: Time | null } // to null: until now
export type Money = { cost: Cost; model: string | null; usd: Record<string, number | null>; beats: Record<string, Time[] | null> }

// T5: chats(raw): Chat[]   turn(raw): string | null   chatOf(doc, runs): string | null   lead(facts): Lead
export type Chat = { id: string; state: string; updatedAt: Time; worktreeId: string | null }
export type Facts = {
  doc: Doc; runs: Run[] // of the item, newest first
  asked: Time | null // the oldest open question
  prs: Pr[] | null; chats: Chat[] | null; turn: string | null; model: string | null
}
// T5: pulls(given): Pulls   OPEN: the text of the request   named(missing): the text of the request
export type Given = {
  docs: Doc[]; whose: Whose
  open: Map<string, unknown>; all: Map<string, unknown> // by repository, the JSON of its answer; no entry: no answer
  repos: string[] // those that are asked
  named: Map<string, RowPr | null> // `owner/name#7`; null: GitHub knows no such one, or it is not merged
}
export type Pulls = { rows: Map<string, RowPr[] | null>; items: Map<string, Pr[] | null>; missing: string[] }
```

and these functions, each a few lines:

| Function | Gives |
|---|---|
| `checkout(folder)` | `{main, git, branch}` from the files of git, without a program: `.git` as a folder, or as a file that points to one, with its `commondir` and `HEAD`. `null` outside a repository. Apex's folder is `<git>/apex` |
| `homesOf(folders)` | `Home[]`, by the rule of the ids. A folder without `.apex/milestones` is left out |
| `fromFolder(home, folder)` | `Where`, for a path from `.apex/` on, of an item, a part or anything in it |
| `fromBranch(home, branch)` | `Where`: `apex/` or `fwx/`, then `[<subproject>/]<milestone>-[heal-]<number>`, then `.`, `-` or the end. The part is `<number>.<k>` in a phase, and in a heal the next number (`apex/v2-heal-07-33-...`) |
| `agentId(part, unit, run?)` | by the rule of the ids |
| `kept(memory, path, parse)` | what `parse(text)` gave. It is read again only when its size or time has changed. A file that cannot be read or parsed right now keeps its last value, one that is gone is `null` |

**How a repository is written.** `repo`, `main`, `homes`, `roots` and the keys of `open` and `all` are always the text that `checkout(folder).main` gives: the full path, with `/` only. Orca gives paths with `/`, and Node's path functions on Windows give `\`. `read` passes `homes` and `roots` through it first and keeps each once, on Windows without regard to large and small letters. A row in the test of `inside.ts`: the same folder with `/` and with `\` is one repository.

**A reading never waits for a program,** the first one included. It takes the files as they are now and the answers that are there, and starts what is due. What an answer changes is in the next picture. With `wait` it goes on until nothing is due.

| Program | How often | Limit | What rests on it |
|---|---|---|---|
| `orca agent list --json` | 5 s | 5 s | the orchestrator's line |
| `orca agent read <chat> --limit 1 --json` | 5 s, for a chat with a question open in its item | 5 s | whether it has ended its turn |
| `apex wave list --json`, in each root with a run file that says `active` | 15 s | 10 s | `live` |
| `gh api graphql` with `OPEN`, in each repository of the items (0.9 to 1.1 s) | 30 s | 20 s | open pull requests, their checks, whose move it is |
| `gh pr list --state all --limit 1000 --json number,title,url,headRefName,state,mergedAt,isCrossRepository`, in the same (2.8 s for Plasma) | 10 min, and when an open one is gone | 30 s | merged ones, the repairs of the heals |
| `gh api graphql` with `named`, once for all that `missing` names | 10 min, never again for one that was found | 20 s | a heal's pull requests elsewhere |
| `git rev-list --count --no-merges --ignore-missing <branches of the item's runs> --not refs/remotes/origin/HEAD`, for the items of the picture | 15 s | 5 s | `commits`; 0 is `null`, and so is a repository without `refs/remotes/origin/HEAD` |

The repositories of the items are the homes, and each root with a run of one of their items. One whose git config names no `github.com` is not asked.

**What does not answer** takes away only what rests on it. An answer stays good for twice its interval. A program that failed, or is still out after its limit, is named in `silent` with the time of its last answer; of several repositories the oldest counts. No answer from GitHub does not hide a question that is known.

**What was not taken over from `reader-input.md`,** checked in the code:
- Three more names for the folder of a report (P3): the folder that `report` names is there for all 698 workers that have one.
- Codes for the start of a run, its reports and a round (P2): the settled page draws when a step began and ended, and a failure. Those have codes, and the times come from the same files.

**Imports** end in `.ts`, because Node runs these files as they are and the factory phase takes them over like that. Orca loads them too (`../research/trials.md`).

### T1: the shape, the type check and their job
- `shape.ts` as it stands in `panel-shape.md`, and `accept(value)`: the picture, or `newer` when its number is higher, or `unreadable`. `inside.ts` as above. `sample.json` is `../research/panel-sample.json` as it is; its names are invented.
- `orca-ui/package.json` gets everything that this part and the next one need, so that only this pull request changes it: `typescript` 7.1.2, `@fontsource-variable/geist` and `@fontsource-variable/geist-mono` (both 6.0.2, OFL-1.1), each at exactly that version, and the scripts `types` (`tsc -p .`) and `test` (`node test.mjs`).
- `tsconfig.json`: only `../orca/src/reader` for now, strictly, with Node's types, imports that end in `.ts`, and only types that can be stripped (`erasableSyntaxOnly`). The old page stays out until 02.3, which brings the new one in and deletes the old. The files that import Orca's types stay out for good. The import of a style sheet is the one thing TypeScript 7 refuses in today's page: `"noUncheckedSideEffectImports": false` settles it (tried with 7.1.2). Set it now.
- `test.mjs [name...]`: starts the `*.test.ts` files of `orca/src/reader/` and `orca-ui/src/` whose name begins with one of the names, or all, with Node's own runner, and prints how many files and tests ran. Zero is exit 1. It finds the folders from `import.meta.dirname`, so it works from the root and from `orca-ui/`.
- `build.mjs`: a font (`.woff2`) goes into the style sheet as data (`loader: {'.woff2': 'dataurl'}`), in the build of the panel and in that of `--preview`. `--check` compares **every** file of the built folder except `index.html`, and names one that is missing or too many. Today it knows three names. The page of `--preview` also loads `settled.js` beside it when that file is there: 02.3 needs it, and then does not touch this file.
- `checks.yml`: a job `Sidebar` on Ubuntu, in the form of the job `site`: install with `npm ci`, `npm run types`, `npm run check`, `npm test`. It runs in every pull request. Actions pinned as in the other jobs. The job of the factory phase is called `TypeScript`; this one stays apart from it.
- `orca-plugin.json`: only the description and the version (`0.3.0`). A text that is right for the old and the new page: "What Apex is doing in this project: the phase at work with its waves and agents, its pull requests, what happened, and the other phases." No right is added.

Done when both tests pass, `npm run types` has no error, and `python3 tests/test_workflows.py` and `tests/test_gitattributes.py` pass. That the bundle built on Windows is the same as on Ubuntu is shown by the job.

### T2: phases and heals from the documents
Reads each home: `.apex/milestones/` and `.apex/subprojects/<name>/milestones/`, and in Apex's folder `leads/` and `sessions/`. Not `apex phase list`, which may fetch from the remote. Documents are read where the main checkout has them.

| Field | Rule |
|---|---|
| `name` | what stands after the colon of the title of `context.md` (a heal: `status.md`; a milestone: `milestone.md`). When that is the name of the folder, or there is none, the folder's slug in words with a capital. A milestone whose title still has `<` in it: `null` |
| `current` | the highest milestone of its project or subproject |
| `state` | a phase: its last `stage` row, `closed` is `done`, `cancelled` is `cancelled`, none is `todo`, any other `active`. A heal: `done` with the line `Closed:` (as `heal_open` in `state.py` reads it), also when it was given up, else `active` |
| `closed` | a phase: the time of that row when it is `closed` or `cancelled`. A heal: the day of its line |
| `usd` | `total.usd` of `research/cost.json`, by the rule of `panel-shape.md`. The parts with a run are those whose folder has the file or an `audit.tsv` |
| `goals` | `criteria` of the phase's own `plan.md`, `met` always `null` here |
| `parts` | the subphase folders, for a heal its numbered folders. One that was cancelled is left out |
| `waves` | from the part's own `plan.md` (the phase's has one task for each subphase). The title of a task: `title`, else its heading `### T1: ...`, else its id. Harness and model: `agents.executor` (else `claude`) and `models.executor.<size>` of the home's `.claude/apex.json`, else `null` |
| `events` | `stage` and `checks` (from an `evidence` row, `ok` when `rc` is 0), of the item and its parts |
| `note` | `leads/<key>.json`, as the guide describes it under `apex stage` |
| `sessions` | the files of `sessions/` whose `phase_dir` is the item's folder, `.fwx/` read as `.apex/` (not `*.budget.json`), and `claude` of the note, each once |

- **The line of a heal**, directly under the text of `Closed:`: `Pull requests: 554, 555, example/other#71`. A number alone is of the project's own repository. Only this line and the name of the branch count.
- `skills/heal/SKILL.md`, step 8 only: when the heal is closed, write that line, with every pull request of the heal that was merged, and leave it out when there is none. The template, the guide (the section `apex heal`) and the website page say the same. Step 6 and the text about issues belong to the factory phase: leave them.

Done when the test passes, with `python3 tests/test_agent_guide.py`.

### T3: runs become subphases, waves and agents
**`findRuns`** reads `state.json` of every run in Apex's folder of each root. The first rule that fits says where a run belongs. Tried on all 190 runs here.

| # | The run | Belongs to |
|---|---|---|
| 1 | `part_dir` begins with `<home>/.apex/` (`/` and `\` alike, on Windows also large and small letters) | that home, by `fromFolder` |
| 2 | it lies in the home's own repository, and `part_dir` has a `.fwx/` in it | that home, by what follows it |
| 3 | it lies in the home's own repository, and `part_dir` has no `.apex/` in it | that home, by `fromBranch`. 19 runs of the clean-up |

- When no rule fits, or the documents have no such folder, or for rule 3 no such number, the run belongs to nobody and is not shown (87 runs of phases whose folders are gone).
- **The number of the piece always comes from the last folder of `part_dir`**, also when that folder is a temporary one: the runs of piece 15 of the clean-up lie on a branch that is named after piece 10.
- `live` is false when the file does not say `active`; else what `alive` says for that run, and `null` when it says nothing. `bad` is true when the file says `failed` or `needs-owner`, and also when it says `active` and `alive` says that it is dead.
- `orca` is `flags.orchestrator` without `orca_session_id:`. `doing` comes from `step` (`wave 2`: step `wave`, `n` 2, `of` the number of `args.waves`), only of a run that is `active` and not dead.
- **`whose`**, in this order: a run in that repository has this branch, or it is `apex-wt/<run>-<unit>` of one; in a home's own repository, `fromBranch`, when the documents have it. A branch whose run belongs to nobody here is nobody's: another project's phase may be built in this repository under the same number.

**`readItem`.** The state of an agent, first rule first, over the newest try of its unit:

| # | In `workers` | State |
|---|---|---|
| 1 | `state` is `stopped` | `stopped`, also a Gemini seat at its usage limit |
| 2 | `released`, and `line` fits `/^(done\|reviewed\|verdicts)(\s\|$)/` | `done` |
| 3 | `released` | `failed` |
| 4 | `live` is false | `failed` |
| 5 | `asking` is set | `asking`, `asked` is `ask_since` |
| 6 | else | `working` |

| In `state.json` | Role | Step |
|---|---|---|
| unit begins with `fix` or `resolve` | `fix` | one step `fix` for each such unit of a run |
| `executor` | `build` | the wave of the task, by the plan, else by `args.waves` |
| `reviewer` | `review` | one step `review` for each round (`r1`, `r2`) of a run |
| `security-reviewer` | `security` | the same |
| `review-verifier` | `check` | the same |

- The build steps come first, by wave. The others follow by the earliest `started`, and `n` counts on through the part for each kind, since every run begins again at `r1`.
- Agents of the plan without a worker stay `todo`, or are `done` when the newest run has them in `args.done`, or when their part is `done`.
- `ended` is the time of the file `<run folder>/reports/<name>/report.json`, where `<name>` is the last folder but the file in `report`. The path itself is not used: 390 of 698 name a folder from before the rename. No `report`, no `ended`. `result` comes from `line` (`commits=3`, `findings=2`).
- `work` has one entry for each try: `from` is the start of its run, `to` is `last` of the run, or now while it is `active` and not dead.
- `met`: the runs of a close (`args.from` is `close`, or without that key `-close-` in the name) whose folder is the item's own, oldest first, and in each the `*-findings.json` by their number. Each file overwrites only the goals it names, since a second round names none. `yes` is met, `no` and `unproven` are not.
- `findings`: `found` and `fixed` of `findings_cost` in `cost.py`, `null` when no run has a findings file.
- `events`: `wave-`, `review-` and `fix-started` at the first start in a step, `-ended` when all its agents have ended, `failed`, and `asked` for a question that is open.
- The state of a part: `done` when the item or the part is closed; `todo` when it has no run and its stage is none or one before `executing`; else `active`.
- Which parts are shown: those with a run, and in an open item also those whose plan is still to come. In a closed one a part that was never built is not shown. The clean-up has 24: 01, 07 to 23, 25, 26 and 30 to 33. The numbers 02 to 06 have no folder, and 24 and 27 to 29 have one and were never built. A part with a run and no folder has the slug of `part_dir` in words, with a capital, as its name.

The test is one table: the state of a run in a few lines, and what a person should see. Its cases are the hard ones of the settled page: a second try, a dead run, five rounds of review, sixteen agents in a wave, a subphase that has not begun.

### T4: money and signs of life
| What | Rule |
|---|---|
| The folder of an agent | `<CLAUDE_CONFIG_DIR, else .claude in the home>/projects/<worktree, each letter that is no a-z, A-Z or 0-9 as ->`, with every `*.jsonl` in it at any depth |
| Which calls are an agent's | those from `from` to `to` of its `work`, in that folder. Orca gives the path of a removed worktree to a later one, so one folder can hold the transcripts of two runs (issue 143). Tried on all 610 worktrees here: no two such times overlap. The same for `beats` |
| The chat that leads | `<session>.jsonl` in any folder of `projects/`, without the lines that have `isSidechain`, between `from` and `to` of `talk`: `by.lead`. Its subagents, in `<session>/subagents/*.jsonl` beside it: `by.plan`. Without a session or without `from`, both are `null` |
| `by.build`, `by.review`, `by.fix` | the sum over `work` with that `by`; 0 when there is none, `null` when the folder of a Claude agent in it has no transcript. As in `cost.py`, that kind is then not in `cost.usd` either |
| `usd` of an agent | the sum of its tries, `null` when one of them could not be read, has no price, or is another program's |
| `unpriced` | the harnesses of `work` other than `claude` |
| `model` | the word of `data/prices.json` that the last call of the chat has in its model |
| `beats` | the times of its calls. More than 48: its time in 48 equal steps, the first call of each |

- A message counts once, at its last line. What counts as a call, its tokens and its price are the rules of `_usage`, `_tokens` and `price` in `lib/apex/execute/cost.py`. `data/prices.json` is found from `import.meta.dirname`.
- A file that grew is read from where the last look ended; half a line at the end waits for the next look. A line without `"usage"` in it is not parsed.
- Never a text: only numbers, times and the model leave this file.

### T5: who leads, what waits, and the pull requests
**`lead.ts`.** `chatOf`: the chat of the newest run, or that of the note when its time is later. The first rule that fits:

| # | Fact | `state` | `since` |
|---|---|---|---|
| 1 | a question is open, and `turn` is `done` | `waiting` | `asked` |
| 2 | a pull request has `owner_merges`, also in a closed phase | `waiting` | its `since` |
| 3 | the item is closed or cancelled | `done` | `closed` |
| 4 | the chat is not known, or Orca has not answered or does not list it | `null`, never "stopped" | `null` |
| 5 | the list says `blocked` or `waiting` | `waiting` | `updatedAt` |
| 6 | the list says `working` | `working` | `null` |
| 7 | the newest run is `bad` | `stopped` | its `last` |
| 8 | no run lives, and the stage is `postmortem`, or that of the newest part is `phase-review` | `waiting` | `stageAt` |
| 9 | the list says `done` | `idle` | `updatedAt` |

The newest part is the one with the latest stage row or run. `doing` is that of the newest run.

**Two answers of Orca hold the text of chats:** `orca agent read`, and also `orca agent list` (`lastAssistantMessage` and `title`). `chats` and `turn` cut them down where they come in: of the list only `orcaSessionId`, `state`, `updatedAt` (thousandths of a second there) and `worktreeId`, of the read only `result.state`. Nothing else ever sees the rest.

**`pulls.ts`.** An open pull request belongs to `whose(repository, branch)`, none from a fork. So does a merged one, and it also belongs to the heal that names it, each once. `items` and `rows` are `null` while an answer that they rest on is missing. `missing` has the named ones that are in no list of `all`, by the address in `url`, and not in `named`.

`OPEN` is the query of `lib/apex/commands/pr.py` for all open ones (`pullRequests(states: OPEN, first: 50)`), with `title url isCrossRepository headRefName` and without `isRequired`, which takes the number of a single one. It is sent with `-F owner='{owner}' -F name='{repo}'`, which `gh` fills in from the folder. Tried on both repositories.

| Field | Rule |
|---|---|
| `checks` | of each name the newest run (`_newest` and `_verdict` in `pr.py`), all but `Review gate`. `null` when there are more than 100 |
| `owner_merges` | the rule of `can_merge` in `lib/apex/commands/panel.py`, all of it: open and no draft; the text of `Review gate` has "owner merges", or the label `review` is there; the gate says that the review has passed (`success`, or "review record valid", or "CI alone"); at least one check, and all are green; `mergeStateStatus` is not `DIRTY`. Without a gate never: nobody said so |
| `since` | the time of that status of the gate |

The gate writes "owner merges" on every critical pull request from its first minute, so the words alone would call for the owner while the review still runs. One that is green and that nobody armed is not the owner's here: arming is the lead's work.

### T6: one picture, and a command that prints it
- `read(input)` gives a `Reading`, by the two tables of the approach. `alive` is `run` and `alive` of each row of `{"runs": [...]}`. Repositories run side by side.
- `active` holds every item with a run that is `active` and not dead, with a pull request that is the owner's, and each open one whose leading chat is in Orca's list, also when that chat works in the main checkout (issue 135). It goes over all homes. Which items are in `active` is decided with the last answer that came, however old it is; only the values that rest on it go away. A row in the test: Orca answers once and never again, and the item is still there, with `lead.state` `null` and `orca` in `silent`.
- `view`: `whose` of the repository and branch of `at`, else the only item of `active`, else `null`.
- `items` are those of `active`, `view` and `want`. Only for these `readItem` and `money` are called. `talk` runs from `first` to `closed`.
- What is joined here: `usd` and `beats` of each agent; its `started`, the first of its beats, else that of the run; `met` into the goals; the events of the documents and the runs with a `merged` for each pull request, the newest 40; `started` of the item, `first` or its first run; `pieces` of a row, the number of parts that its runs name; `places`.
- `main.ts --home <main checkout>... [--also <repository>]... [--at <folder>] [--item plasma:v2/heal/07]... [--time]` prints the picture as JSON. It waits for the programs. With `--time` it prints the time of a first reading that waits and of a second that does not, the size of the picture and the age of each answer. It is for the lead and for tests by hand, not a command of Apex. It finds the programs on the `PATH` by their full path, and Apex as `bin/apex` of its own checkout.
- The guide gets a short text, `#### The reader in TypeScript`, at the end of `### apex panel`, which stays: what it reads, the number of the shape, `main.ts`. A heading that begins with `### apex` would be taken for a command. For the note in `leads/` it points to `apex stage`.

- A wrong value that comes from a file of T2 to T5 goes into the report, with the item and the rule. It is not repaired and not worked around here.

Done when the test passes, with `python3 tests/test_agent_guide.py`, and the four real items of the first criterion print a picture without an error.

**An owner step follows this part:** the merge. The pull request holds `package.json`, its lock file, a workflow and `orca-plugin.json`, so it is critical. These are all the critical files of the whole phase in Apex, on purpose. The part's report shows the picture of a real phase beside the sidebar of today.

## Size
Normal, six tasks in three waves. The four in the middle share no file and no open question: what they meet at is written in `inside.ts`. The first to give way, if it grows, is the event list of a run, never the states.
