---
{
  "size": {"tag": "normal", "parts": 1, "agents": 4},
  "criteria": [
    {"id": "C1", "text": "For a real phase the reader says the same as the files, git and GitHub: names, states, waves, agents done, start times, since when something waits, commits, findings, goals, checks, pull requests, and the price of Claude's work. What is not known is empty, and no number is made up.", "measure": "`node orca/src/reader/main.ts` on four real items: the factory phase of Plasma (v2/07), its clean-up (v2/heal/07, 24 pieces with a run here), a phase without subphases, and an older phase with no run here. The lead lays each beside `apex panel`, `apex wave list --json`, `apex wave cost` and `gh pr list`, and names each difference in the report. The price is within one cent of `apex wave cost` for the same runs."},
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
      "files": ["orca/src/reader/shape.ts", "orca/src/reader/sample.json", "orca/src/reader/shape.test.ts", "orca-ui/package.json", "orca-ui/package-lock.json", "orca-ui/tsconfig.json", "orca-ui/test.mjs", "orca-ui/build.mjs", ".github/workflows/checks.yml", "orca/orca-plugin.json"],
      "depends_on": [],
      "tests": [
        {"run": "node orca-ui/test.mjs shape", "measures": "that a picture of a newer Apex is refused with a word of its own, and that the sample is a whole picture", "red": "with the number of the shape not looked at: `a picture with schema 2 = drawn, want newer`"}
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
        {"run": "node orca-ui/test.mjs runs", "measures": "that the agents of all runs of a phase stand in their subphase and wave, each once, with the state a person would call right", "red": "with only the newest run read: `agents of 07.1 = 2, want 7`; with a second try counted again: `agents of 07.1 = 8, want 7`; with a worker of a dead run taken as asking: `T2 = asking, want failed`"}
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
        {"run": "node orca-ui/test.mjs money", "measures": "the dollars of a transcript that grows between two readings, a model without a price, and how many dots an agent gets", "red": "with a message that was written on three lines counted three times: `dollars = 57.6, want 19.2`; with a file read again from its start: `dollars after 10 new lines = 38.4, want 19.4`"}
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
        {"run": "node orca-ui/test.mjs pulls", "measures": "whose move a pull request is, since when, which phase or part it belongs to, also under the old name of the branches, and that a check that was started again counts once", "red": "with only the new prefix read: `pull requests of 01-alpha = 0, want 1`; with the words of the gate alone: `critical [area:gate]: no review record; owner merges = the owner's, want not yet`"}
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
        {"run": "node orca-ui/test.mjs read", "measures": "one whole picture of a toy project in a temporary folder with two repositories, the same picture when one of the programs fails or never comes back, and that no text of a chat is in it", "red": "with a run looked for only beside its documents: `agents of 07.1 = 0, want 3`; with a program that failed taken as an empty answer: `a run whose life is not known = dead, want not known`; with the second reading waiting for a program: `the second picture = none, want one`; with the row of `orca agent list` passed on whole: `the picture holds \"last words of the chat\"`"}
      ],
      "size": "normal",
      "ui": false,
      "review": "blocking"
    }
  ],
  "security_review": true,
  "not_built": [
    {"what": "The price over time, codes for why something stopped, and accepted goals", "why": "Nobody writes them today. The shape has a place for them, and the new loop of the factory phase brings them."},
    {"what": "A type check of the plugin's worker in the checks", "why": "It needs the types that Orca writes itself, and no runner has Orca. Orca's types in a package would bring it. Until then the lead runs it on this PC."},
    {"what": "A stored copy of what was read, on disk", "why": "One full reading takes well under a second. The memory of the running worker is enough."},
    {"what": "Reading runs of other repositories under the old name of the framework", "why": "The owner's decision in `context.md`: those in the project's own repository are read, the others are not shown."}
  ],
  "later": [
    {"what": "The removal of `apex panel`", "why": "The factory phase measures itself with it. The lead files it as an issue for after the pull request that brings 07.1, 07.3 and 07.4 to master."}
  ]
}
---

## Goal
The new sidebar shows the whole of a phase, and today's program sends only its newest run. This part writes the program that reads everything there is, over the files that runs write today, and puts a check on the sidebar's code for the first time. The owner's sidebar does not change yet.

## Approach
Read `## Rules for every task` in `../plan.md` first. The shape is `../research/panel-shape.md`, each field with its source: it is the contract of this part. The rule for the orchestrator's line is `../research/waits-for-you.md`.

This part carries out "This phase writes the reader of the data in TypeScript", the runs in other repositories, the goals, the price and "Waits for you" of the assumptions in `context.md`.

**Shape of the code.** `orca/src/reader/` holds functions that take folders and facts and give the picture. Two ways were weighed: each function starts the programs it needs, or one place asks all programs and hands the answers in. The second: the three slow calls then run side by side, a test needs no fake program, and the factory phase can move the folder without touching Orca. So:

| File | Gives | May |
|---|---|---|
| `shape.ts` | the types, the number of the shape, `accept(value)` | nothing outside |
| `documents.ts`, `runs.ts`, `money.ts` | parts of the picture from files | read files, never write |
| `lead.ts`, `pulls.ts` | the orchestrator's line and the pull requests, from answers it is given | nothing outside |
| `read.ts` | the whole picture, from `{roots, ask, now, memory}`, and the table of how often each program is asked | call `ask`, the one way to a program |
| `main.ts` | the same on the command line, for looking and for measuring | start the programs |

`memory` is an object that the caller keeps between two readings: files by size and time of change, how far each transcript was read, and the last answer of each program with its time. The reader has no other state.

**A reading never waits for a program,** except the very first one. It takes the files as they are now and the last answers. Beside it, each program is asked again when its answer is old enough:

| Program | How often | What rests on it |
|---|---|---|
| `orca agent list --json` | 5 s | the orchestrator's line |
| `orca agent read` | 5 s, only while a question is open | whether the chat has ended its turn |
| `apex wave list --json`, in each repository that holds runs | 15 s, and only while a run file says `active` | whether a run lives |
| `gh api graphql`: the open pull requests with their checks and the text of the gate, in one request (0.7 s) | 30 s | pull requests, checks, whose move it is |
| `gh pr list --state all --limit 1000` (2.8 s for the 537 of Plasma) | at the start, every 10 minutes, and when an open one is gone from the request above | merged pull requests, the repairs of the heals |
| `git` | when the branch has moved | commits |

**What does not answer** takes away only what rests on it, and is named in `silent` with the time of its last answer. No answer from GitHub does not hide a question that is known.

**Three optional fields more than `panel-shape.md`,** which do not change the number of the shape: `prs[].since` (when the gate said that the review is valid), `rows[].pieces` (how many pieces of a heal have a run on this PC, so that the page can open it) and `silent`.

**What the picture leaves out.** The reader gives `{picture, places}`. `places` says for each agent where its worktree, its run and its report are. It stays in the worker and never goes to the page (rule 8 of the shape).

**The names of agents.** Units repeat between runs, so an id is `<subphase or phase number>/<unit>` for a task, and `<number>/<run>/<unit>` for a review or a fix. A task that was started again is one agent: its newest try gives the state, its first sign of life the start.

**Imports** end in `.ts`, because Node runs these files as they are and the factory phase takes them over like that. Tried on 2026-12-31: Orca loads such an import too, in `orca plugin test`.

### T1: the shape, the type check and their job
- `shape.ts`: every field of `panel-shape.md` as a type, optional fields included. `accept` gives the picture, or `newer` when its number is higher, or `unreadable`.
- `sample.json` is `../research/panel-sample.json` as it is; its names are invented.
- `orca-ui/package.json` gets everything that this part and the next one need, so that only this pull request changes it: `typescript` 7.1.2, `@fontsource-variable/geist` and `@fontsource-variable/geist-mono` (both 6.0.2, OFL-1.1), each at exactly that version, and the scripts `types` (`tsc -p .`) and `test` (`node test.mjs`).
- `tsconfig.json`: only `../orca/src/reader` for now, strictly, with Node's types, imports that end in `.ts`, and only types that can be stripped (`erasableSyntaxOnly`). The old page stays out until 02.3, which brings the new one in and deletes the old. The files that import Orca's types stay out for good. The import of a style sheet is the one thing TypeScript 7 refuses in today's page: `"noUncheckedSideEffectImports": false` settles it (tried with 7.1.2). Set it now.
- `test.mjs [name...]`: starts the `*.test.ts` files of `orca/src/reader/` and `orca-ui/src/` whose name begins with one of the names, or all, with Node's own runner, and prints how many files and tests ran. Zero is exit 1.
- `build.mjs`, which has no loader for a font today: a font (`.woff2`) goes into the style sheet as data, since the lead tried that in the panel before this part (`../research/trials.md`; if the trial says no, it becomes a file beside the style sheet). `--check` compares **every** file of the built folder except `index.html`, and names one that is missing or too many. Today it knows three names. The page of `--preview` also loads `settled.js` beside it when that file is there: 02.3 needs it, and then does not touch this file.
- `checks.yml`: a job `Sidebar` on Ubuntu, in the form of the job `site`: install with `npm ci`, `npm run types`, `npm run check`, `npm test`. It runs in every pull request. Actions pinned as in the other jobs. The job of the factory phase is called `TypeScript`; this one stays apart from it.
- `orca-plugin.json`: only the description and the version (`0.3.0`). A text that is right for the old and the new page: "What Apex is doing in this project: the phase at work with its waves and agents, its pull requests, what happened, and the other phases." No right is added.

Done when the test passes, `npm run types` has no error, and `python3 tests/test_workflows.py` and `tests/test_gitattributes.py` pass. That the bundle built on Windows is the same as on Ubuntu is shown by the job.

### T2: phases and heals from the documents
- Reads `milestones/`, and `subprojects/<name>/milestones/` in the same way (the id then begins with the name of the subproject), each `audit.tsv`, `plan.md` and `status.md`, and `research/cost.json` where it is. Not `apex phase list`, which may fetch from the remote.
- The states and days as in the table of the shape. The names: the title of `context.md` or the folder's slug in words; a milestone whose title is still the template's has `null`.
- Planned waves come from each subphase's own `plan.md`. The phase's plan has one task for a subphase, so it gives only the goals (`criteria`) and the subphases. A title: `title`, else the heading `### T1: ...`, else the id.
- Documents may lie on another branch in a worktree of their own (`.apex/` is one). They are read where the project's main checkout has them.
- **The line of a heal**, directly under the text of `Closed:`: `Pull requests: 554, 555, example/other#71`. A number alone is of the project's own repository. Only this line and the name of the branch count, each pull request once.
- `skills/heal/SKILL.md`, step 8 only: when the heal is closed, write that line, with every pull request of the heal that was merged, and leave it out when there is none. The template, the guide (the section `apex heal`) and the website page say the same. Step 6 and the text about issues belong to the factory phase: leave them.

### T3: runs become subphases, waves and agents
- `state.json` of every run in Apex's folder of each repository it is given. `part_dir` says the project, the phase and the subphase; without one, or with one that has no `.apex` in it, the branch does (`apex/v2-heal-07-33-...`, `fwx/...` before the rename), for a run in the project's own repository. Tried on all 182 runs here: 163 by the path, 19 by the branch. The branch says only which phase or heal it is. **The number of the piece always comes from the last folder of `part_dir`**, also when that folder is a temporary one: the runs of piece 15 of the clean-up lie on a branch that is named after piece 10.
- Waves from `args.waves`, agents from `workers`. A fixer or a resolver has no wave: each round of them is a step `fix`. A review round is a step `review`.
- State of an agent, in this order: released with a good last word, `done`; released otherwise, `failed`, or `stopped` when it was ended on purpose; its run is dead, `failed`; `asking`, `asking`; else `working`. Whether the run lives is asked first, or a question of a dead run counts as waiting (a known fault of today's page).
- `ended` is the time of the report file where one was kept, else `null`. `result` from its last line (`commits=3`, `findings=2`).
- `met` of a goal only from the findings of a closing run whose `part_dir` is the phase's own folder. `yes` is met, `no` and `unproven` are not. Everywhere else `null`.
- `findings` from the same files; `events` from what the shape names: `audit.tsv`, the start of a run, its reports, and a question that is still open. No time is guessed.

- Which pieces are shown: those that have a run, and in an open phase or heal also those whose plan is still to come. In a closed one a piece that was never built is not shown.
- `pieces` of a heal: how many of its parts have a run here. A closed heal is read like any other item when it is asked for by its id. The clean-up (07 of Plasma, closed) has 24: 01, 07 to 23, 25, 26 and 30 to 33. The numbers 02 to 06 have no folder, and 24 and 27 to 29 have one and were never built. The 33 of the drawing is its highest number.

The test is one table: the state of a run in a few lines, and what a person should see. Its cases are the hard ones of the settled page: a second try, a dead run, five rounds of review, sixteen agents in a wave, a subphase that has not begun.

### T4: money and signs of life
- Transcripts are found as `cost.py` finds them: the folder of the agent's worktree under `CLAUDE_CONFIG_DIR` or the home, and for the lead the session of the note or the run. The prices are `data/prices.json`.
- A message counts once, at its last line. A file that grew is read from where the last look ended; half a line at the end waits for the next look.
- `usd` of each agent, `by` for the five kinds of work, `null` for an agent of another program and its name in `unpriced`. The rules for what counts are those at the top of `lib/apex/execute/cost.py`.
- `beats`: the times of the messages, at most 48 for each agent, spread over its time.
- Never a text: only numbers, times and the model leave this file.

### T5: who leads, what waits, and the pull requests
- `lead.ts`: the rule and the order of `waits-for-you.md`, as one table in the code and in the test. The chat is the newer of the one the newest run names and the note in `leads/` (02.1), which is read in Apex's folder of the repository that holds the phase's documents, not of the one where a run lies. What cannot be known is `null`, never "stopped".
- The order: a pull request that is the owner's makes the phase `waiting`, also when it is closed, so it comes before `done`. An open question comes before it.
- **Two answers of Orca hold the text of chats:** `orca agent read`, and also `orca agent list` (`lastAssistantMessage` and `title`, filled in nearly every row). One function in `lead.ts` cuts both down where they come in: of the list only the id, the state and `updatedAt`, of the read only the state of the last turn. Nothing else ever sees the rest.
- `pulls.ts`: by the branch of the phase or part, with both prefixes, none from a fork. `owner_merges` by the rule of `can_merge` in `lib/apex/commands/panel.py`: the text of the newest status `Review gate` has "owner merges", **and** it says that the review has passed ("review record valid", or "CI alone"), the checks are green, and nothing conflicts (`mergeable`). The gate writes "owner merges" on every critical pull request from its first minute, so the words alone would call for the owner while the review still runs. `since` is the time of the status that says the review is valid. `gh pr list --json` does not give that text (looked at: only name, state and time), so the open ones come from one GraphQL request, as `lib/apex/commands/pr.py` asks for a single one. A pull request without a gate is never called the owner's: nobody said so.
- Checks as numbers, the newest run of each name only: a check that was started again stands there twice, once as cancelled (the rule is `_newest` in `pr.py`). A pull request that a heal names in another repository is asked for there, once, for its title, address and day.

### T6: one picture, and a command that prints it
- `read.ts` puts it together, with the table of the approach: who is asked, how often, and what rests on the answer. Each program has a limit of its own and runs beside the others. One that fails keeps its last answer for twice its interval; after that its fields are `null`. What does not answer stands in `silent` with the time of its last answer.
- `active` holds every item with a live run, with a pull request that is the owner's, or with a chat that leads it, also when that chat works in the main checkout (issue 135). `view` is the item of the workspace that asked: its branch first, then the only active one, else `null`.
- `main.ts --repo <main checkout> [--also <repository>]... [--item v2/heal/07] [--time]` prints the picture as JSON, or the time of a first and a second reading, its size and the age of each answer. It is for the lead and for tests by hand, not a command of Apex.
- The guide gets a short section on the reader beside the one on `apex panel`, which stays: what it reads, the shape's number, `main.ts`, the note in `leads/`.

Done when the test passes and the four real items of the first criterion print a picture without an error.

**An owner step follows this part:** the merge. The pull request holds `package.json`, its lock file, a workflow and `orca-plugin.json`, so it is critical. These are all the critical files of the whole phase in Apex, on purpose. The part's report shows the picture of a real phase beside the sidebar of today.

## Size
Normal, six tasks. The four in the middle share no file. The first to give way, if it grows, is the event list of a run, never the states.
