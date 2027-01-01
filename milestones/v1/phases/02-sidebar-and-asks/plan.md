---
{
  "size": {"tag": "normal", "parts": 5, "agents": 3},
  "criteria": [
    {"id": "C1", "text": "Live: the new sidebar has replaced the old one, the history of the heals included; the eleven cards show in the chat of a run; a decision page has the new look; the consent window has its new order on Linux.", "measure": "The owner looks at each real thing beside its page in `demo/settled/`: the sidebar and the cards in the real Orca after the pin of Apex has moved, the next real decision page, and the consent window when they next use the Linux PC (that one does not hold the phase open). One `no` fails this."},
    {"id": "C2", "text": "Seen with real work: a phase with subphases from its first wave to its merge, one without subphases, the clean-up with its 24 pieces that have a run on this PC, an older phase with no run on this PC, and the list with the heals.", "measure": "The lead keeps a list of the five with the day the owner saw each at 340 px, and one of them at 280 and 520 px and in light. The first is the first real phase with subphases that runs after the page is live; if nothing fails or stops in it, that case counts as seen on the sample data. The other four are seen at the review of 02.3."},
    {"id": "C3", "text": "True: every value on the page is real or left out, and an empty value leaves no gap that looks like a fault.", "measure": "For the same five, the lead lays the picture of `node orca/src/reader/main.ts` beside the files, `apex wave list --json`, `apex wave cost` and `gh pr list`. One value that is wrong fails this. The price is within one cent of `apex wave cost`; until 02.4 is merged only for an item none of whose worktrees served another part too (danitrrga/apex issue 143)."},
    {"id": "C4", "text": "It helps and it holds: with something waiting or failed the owner finds where within two seconds and one click leads there; when nothing answers the last picture stays and says `no news` with its age, and one silent source takes away only what rests on it; and the programs around it, `apex panel` and the factory phase included, work as before.", "measure": "The owner says it for the first real question and the first real stop, and nothing says `Waits for you` while a review still runs. One reading of the largest item (about 210 agents) takes under 1.0 s; measured before the work: 0.2 s for all run files, and 0.8 to 0.94 s for the programs, which a reading does not wait for. With `gh` taken away an open question still shows; with everything taken away the last picture stays with its age. `python3 tests/test_panel.py` exits 0."},
    {"id": "C5", "text": "Light to keep: few tests, each of something a person would see break, and none that waits for a clock. The types and the bundle are checked in every pull request.", "measure": "The job `Sidebar` is green in the last pull request of the phase and prints how many tests ran; `git grep -nE 'setTimeout|sleep' -- '*reader/*.test.ts' 'orca-ui/src/*.test.ts'` finds nothing. The review of each part names a test that only repeats a type, and it goes."}
  ],
  "tasks": [
    {
      "id": "T1", "part": 1, "subphase": "02.1-small-python-changes", "type": "feature", "wave": 1,
      "files": ["data/prices.json", "lib/apex/execute/cost.py", "lib/apex/plan.py", "lib/apex/commands/stage.py", "templates/phase/plan.md", "agents/planner.md", "docs/agent-guide.md", "tests/"],
      "depends_on": [],
      "tests": [{"run": "python3 tests/test_stages.py", "measures": "which chat Apex notes as the leader of a phase", "red": "on today's code: `the chat that leads 01-alpha = none, want orca-1`"}],
      "size": "small", "ui": false, "review": "blocking"
    },
    {
      "id": "T2", "part": 1, "subphase": "02.2-reader", "type": "feature", "wave": 2,
      "files": ["orca/src/reader/", "orca/orca-plugin.json", "orca-ui/", ".github/workflows/checks.yml", "skills/heal/SKILL.md", "templates/heal/status.md", "docs/agent-guide.md", "apps/webpage/src/content/docs/apex/"],
      "depends_on": ["T1"],
      "tests": [{"run": "node orca-ui/test.mjs read", "measures": "one whole picture of a toy project whose runs lie in two repositories", "red": "with a run looked for only beside its documents: `agents of 07.1 = 0, want 3`"}],
      "size": "big", "ui": false, "review": "blocking"
    },
    {
      "id": "T3", "part": 2, "subphase": "02.3-new-page", "type": "feature", "wave": 3,
      "files": ["orca/src/", "orca/panel/", "orca-ui/src/", "orca-ui/preview/", "docs/agent-guide.md", "README.md", "AGENTS.md", "NOTICE", "apps/webpage/src/content/docs/apex/"],
      "depends_on": ["T2"],
      "tests": [],
      "size": "big", "ui": true, "review": "blocking"
    },
    {
      "id": "T4", "part": 3, "subphase": "02.4-chat-cards", "type": "feature", "wave": 4,
      "files": ["lib/apex/cards.py", "lib/apex/commands/card.py", "lib/apex/execute/cost.py", "lib/apex/routes.py", "templates/card.html", "agents/executor.md", "skills/", "docs/agent-guide.md", "NOTICE", "apps/webpage/src/content/docs/apex/", "tests/"],
      "depends_on": ["T3"],
      "tests": [],
      "size": "normal", "ui": true, "review": "blocking"
    },
    {
      "id": "T5", "part": 4, "subphase": "02.5-decision-page", "type": "feature", "wave": 1,
      "files": ["../../../design/verdict/"],
      "depends_on": [],
      "tests": [],
      "size": "normal", "ui": true, "review": "blocking"
    },
    {
      "id": "T6", "part": 5, "subphase": "02.6-consent-window", "type": "feature", "wave": 1,
      "files": ["../../scripts/consent/omarchy", "../../plasma/cli.py", "../../tests/", "../../docs/agent-guide.md", "../../README.md"],
      "depends_on": [],
      "tests": [{"run": "python3 tests/test_consent_adapter.py", "measures": "that only a deliberate yes runs the command", "red": "with the letter y taken as a yes: `y = yes, want no`"}],
      "size": "small", "ui": true, "review": "blocking"
    },
    {
      "id": "T7", "part": 3, "subphase": "02.7-mail-titles", "type": "feature", "wave": 6,
      "files": ["lib/apex/execute/run.py", "lib/apex/execute/close.py", "skills/execute/references/", "docs/agent-guide.md", "tests/"],
      "depends_on": ["T4"],
      "tests": [{"run": "python3 tests/test_wave_run_steer.py", "measures": "the title of a question as a person reads it, and that a reply still reaches the worker that asked", "red": "on today's code: `title of the question = [p T1 dispatch:ctx_1] which colour?, want p asks: which colour?`"}],
      "size": "small", "ui": false, "review": "blocking"
    },
    {
      "id": "T8", "part": 3, "subphase": "02.8-folder-link", "type": "feature", "wave": 5,
      "files": ["orca/src/worker.ts", "orca/src/worker.test.ts", "orca/src/reader/inside.ts", "docs/agent-guide.md"],
      "depends_on": ["T3"],
      "tests": [{"run": "orca plugin test orca", "measures": "which projects the reading is asked for, from a folder that names two", "red": "on today's code: `the picture in a folder that names shop and till: none, want projects shop, till`"}],
      "size": "small", "ui": false, "review": "blocking"
    },
    {
      "id": "T9", "part": 5, "subphase": "02.9-folder-link-plasma", "type": "feature", "wave": 5,
      "files": ["../../plasma/plugins.py", "../../plasma/adapters/claude.py", "../../tests/", "../../docs/agent-guide.md"],
      "depends_on": [],
      "tests": [{"run": "python3 tests/test_plugins.py", "measures": "what each project of a group has in its settings file", "red": "on today's code: `shows of shop = None, want [shop, till]`"}],
      "size": "small", "ui": false, "review": "blocking"
    },
    {
      "id": "T10", "part": 3, "subphase": "02.10-severity", "type": "feature", "wave": 7,
      "files": ["orca/src/reader/", "orca-ui/src/", "orca-ui/preview/", "orca/panel/", "docs/agent-guide.md"],
      "depends_on": ["T3"],
      "tests": [{"run": "node orca-ui/test.mjs pulls", "measures": "the severity of a pull request and the tags that decided it", "red": "on today's code: `#7 is severity undefined, want critical, decided by gate and keystone, also docs`"}],
      "size": "small", "ui": true, "review": "blocking"
    }
  ],
  "not_built": [
    {"what": "The bar over the message box", "why": "Orca has no place for it. 02.3 asks Orca for one and links the asking in an issue. It is built when the place is there."},
    {"what": "The new page inside another host", "why": "That host has no place for a panel of a plugin. A file with seven functions is the seam for later."},
    {"what": "A consent window for Windows", "why": "The assumptions of `context.md` leave it out."},
    {"what": "The threads of the factory in the sidebar", "why": "They do not exist yet. The shape lets the page skip a kind it does not know, so they can be added as rows of their own."},
    {"what": "Titles in the plans of this phase", "why": "The installed Apex refuses the key. The reader takes the headings of the tasks."},
    {"what": "A test that compares pictures of the page", "why": "The owner looks at each state, and the preview lists what does not fit. A fault that comes back twice would bring it."}
  ],
  "later": [
    {"what": "The removal of `apex panel`", "why": "The factory phase measures itself with it. The lead files it as an issue for after the pull request that brings 07.1, 07.3 and 07.4 to master."},
    {"what": "Why an agent stopped, when it ended, and the price over time", "why": "The new loop of the factory phase writes them as optional fields. The page has their places."},
    {"what": "The website's list of commands is made from texts that are not in this repository", "why": "The factory's plan found it. This phase changes two entries by hand; the lead changes the source too, or files it."},
    {"what": "The expected severity of work without a pull request, and its dashed pill on the subphases that are not done", "why": "They need the tag rules in TypeScript, which 07.8 of the factory phase brings. `02.10-severity/plan.md` has the drawing and the measured numbers."}
  ]
}
---

## For the owner
**What is left to decide: nothing.** Say `execute` and it starts.

**What is new on the page since your yes.** Three small things in the same look, which were missing: an old heal opens from its row, a pull request that is yours to merge has the small mark and says so on top, and the opened price says what it counts.

**The clean-up shows 24 pieces, not 33.** Its numbers go up to 33, but nine of them were never built, so there is nothing to show for them.

**What is built first.** The small Python pull request that everything else needs, and beside it the decision page and the consent window, which need nothing from the others.

**What you see, and what you do**

| Step | What you see after it | What you do |
|---|---|---|
| 02.1 Three small changes in Python | Nothing new | Say yes in Orca, so that the lead may show you the sidebar from the work in progress. The rights are the same as today. It merges by itself |
| 02.2 The reader | A real phase as data, beside the sidebar of today. The sidebar has not changed yet | Merge one pull request |
| 02.3 The new page | **The new sidebar in your Orca, with your real phases,** the list and the heals | Look, and say what does not fit. Read the short text to Orca. It merges by itself. Then it goes live: you merge one line in your settings repository |
| 02.4 The cards | The eleven cards in the chat, with what each wave did | Look. It merges by itself |
| 02.5 The decision page (can come at any time) | The next page that asks you something, in the new look | Look. It merges by itself |
| 02.6 The consent window (can come at any time) | The new order, on your Linux PC | Merge one pull request. Then `plasma update` on the Linux PC, whenever you sit there |
| 02.8 and 02.9 A folder says which project it belongs to (new, your wish of 31 December) | The same sidebar in the folder of your bot, with the phases of Plasma and Apex together | Merge two pull requests at most, one of them a line in your settings repository |
| 02.10 Why a pull request is yours (new, your wish of 1 January) | In "Before the merge" a pill with the severity and the tags that decided it | It merges by itself |
| 02.7 The titles of the mails, last | Readable rows above the cards | It merges by itself. Then the second and last time that Apex goes live: the same one line |

So: two merges of real work, two merges of one line, a yes in Orca, a look at four things, and the Linux PC when it suits you.

- **The yes in Orca** may be asked again after 02.2, after 02.3 and when the page goes live, because Orca ties it to the version and the files of the plugin. Each time the lead shows you the list of rights, which stays the same, and you say yes: half a minute.
- **Going live** cannot happen while a run is open anywhere, so the lead agrees on the moment with the chat of the factory phase and tells you when to merge the line.
- **The text to Orca** asks for a place over the message box. It goes out under your name, so nothing is sent before you have read it.

After the last step you use it. The phase is closed when you have seen a real phase with subphases in it, from its first wave to its merge.

**What it costs.** A rough guess, made like the one of the factory phase: 1% of a Claude week is about 27 USD at list price. A small task is taken as 6 to 15 USD, any other as 12 to 35.

| Part | Tasks | Share of a Claude week | Days of work |
|---|---|---|---|
| 02.1 | 3 small | 1 to 2% | half |
| 02.2 | 6 | 3 to 8% | 1 to 2 |
| 02.3 | 6 | 3 to 10%, with one round of your corrections | 1 to 3 |
| 02.4 | 5, one large | 2 to 6% | half to 1 |
| 02.5 | 1 large | 1 to 3% | half to 1 |
| 02.6 | 2 | 1 to 2% | half |
| 02.8, 02.9 | 2 | 1 to 2% | half |
| 02.7 | 1 | up to 1% | half |
| Together | 24 | 11 to 32% | 4 to 8, without the time a step waits for you |

How sure: that it is between these numbers, fairly; where between, not at all. No page of this size was measured, and each extra round on the look costs 1 to 2%. The closing reviews of the seven pull requests come on top, perhaps a quarter more. The factory phase, which runs at the same time, was guessed at 17 to 48% for its first five parts, so both may not fit into one week. When they do not, the lead of this phase waits: it starts no new wave and no close above 85% of the week or 80% of the 5 hours. After 02.1 the lead replaces this table with what was measured.

## Goal
The owner sees at one glance where each phase stands, what works, what waits for them and what it costs, and where they are asked something it looks and reads the same everywhere. Today the sidebar shows one run at a time, says nothing from the main checkout, goes blank when a reading fails, and the chat shows raw lines.

## Approach
Five pieces for the owner to review, in nine folders. Two of the pieces have a small pull request of their own beside them: the Python changes, which go in first, and the titles of the mails, which go in last.

| Folder | Piece | Decisions of `context.md` |
|---|---|---|
| 02.1 | the reader | "Three small changes in Python" |
| 02.2 | the reader | "This phase writes the reader of the data in TypeScript", the runs in other repositories, "Waits for you", the price, the line of a heal, the type check |
| 02.3 | the page | the look, the menu, the goals, "Idle", the map, the orchestrator's line, the click, other phases, the small mark, no buttons, the history of the heals |
| 02.4 | the cards | "In the chat, finished waves show as one card", "The cards in the chat get more to read and stay low" |
| 02.5 | the decision page | its options as tabs, the bar at the bottom |
| 02.6 | the consent window | a calmer order, on Linux |
| 02.8, 02.9 | the sidebar | "The sidebar is the same wherever the owner is, also in the folder of a bot" |
| 02.10 | the sidebar | "The severity of a pull request is a tag in "Before the merge"" |
| 02.7 | the cards | "Orca's own message rows [...] get a title a person can read" |

In commands and stage rows, "part 3" is the folder 02.3.

**Added on 31 December: 02.8 and 02.9,** the link of a folder to its project, one small task in Apex and one in Plasma, because a run works in one repository. They need nothing from each other and come after 02.4 and before 02.7.

**Added on 1 January: 02.10,** the severity of a pull request, one small task in Apex. The owner chose its look from two drawings. It comes after 02.7.

**Order.** 02.1, 02.2, 02.3, 02.4 and 02.7 are in Apex, one after the other on one branch. 02.5 and 02.6 are in two other repositories and start beside 02.1, one at a time. While 02.2 waits for the owner's merge, the lead already builds 02.3 on top of it; only the pull request of 02.3 waits. 02.4 is built beside 02.3 since 2026-12-31, on a branch of its own from the head of 02.2, because the owner asked for the cards; the texts that both change are joined by whoever merges second.

**To try first, before anything is built on it.** The lead's own work, written into `research/trials.md` with what was seen.

| Trial | When | If it fails |
|---|---|---|
| `orca agent list`, `show` and `read` from the plugin's worker. Half shown while planning: the first of them answers from a shell with almost no environment, and the worker already starts Orca's command line today | after the approval, before 02.2 | Stop. The orchestrator's line and "Waits for you" rest on it: 02.2, task 5, is planned again with what the run files alone say, and the owner hears it |
| The same trial: a report under the git folder of the main checkout opens in an editor tab, by `editor.open` or by `orca file open` | the same | The click opens the pull request of the subphase |
| The same trial: a font inside the style sheet shows in the panel, and an import that ends in `.ts` loads in the worker (in `orca plugin test` it does) | the same | The font is a file beside the style sheet. The build file knows both |
| A click on a working agent: its own tab, or else its workspace | the same | The workspace, as the decision allows |
| One card in a real chat, made by a few lines of Python that put facts into the drawn page, and shown with one line in the reply | during 02.1 | 02.4 is not started, and the owner hears it |
| How Orca's row shows the title of a mail | the first real mail of a run, at the end of 02.1 | 02.7 is not built, and the owner hears it |
| One reading for about 210 agents under one second. Half shown while planning: 182 run files with their findings take 0.2 s | 02.2, task 6 | Nothing waits for a program any more, so only the reading of files can be too slow: then transcripts are read less often than run files |

**How each folder is built, reviewed, recorded and merged**

| Folder | Built | Close and record | Severity, who merges |
|---|---|---|---|
| 02.1 | `apex wave run` in Apex's worktree | `apex wave close --phase <02.1>` | high: GitHub, after two reviewers |
| 02.2 | the same | the same with 02.2 | **critical: the owner.** It holds every critical file of the phase in Apex: `package.json` and its lock, the workflow, `orca-plugin.json` |
| 02.3 | the same | the same with 02.3 | medium: GitHub |
| 02.4 | the same | the same with 02.4 | high: GitHub, after two reviewers. It repairs the price in `cost.py` |
| 02.5 | by hand, one agent, in a worktree of the design plugin | one reviewer, the record posted with `apex tags record`, a copy in the folder | medium: GitHub |
| 02.6 | `apex wave run` started in a worktree of **Plasma**, with the full path of this folder | `apex wave close --phase <02.6>` from there | **critical: the owner** |
| 02.8 | `apex wave run` in Apex's worktree | `apex wave close` of its folder | by its tags |
| 02.9 | `apex wave run` in a worktree of Plasma on `apex/v1-02-folder-link` | `apex wave close --phase <its folder> --pr <N>` there | by its tags |
| 02.7 | `apex wave run` in Apex's worktree | the same with 02.7 | high: GitHub |
| 02.10 | the same | the same with 02.10 | medium: GitHub |

A close is always given one folder, never the phase. So no record ever covers two repositories (danitrrga/apex issue 134), and each reviewer is asked only for the criteria of that folder. The five criteria of this file are never asked of a reviewer: the lead checks them with the owner. After each merge the branch starts again from the new default branch. The severity is what the catalogue says today for the listed files; the close prints the real one.

**Beside the factory phase.** It builds on its own branch of the same repository now, and its 07.1, 07.3 and 07.4 come to master together. None of its parts 07.1 to 07.5 changes `cost.py`, `plan.py` or `commands/stage.py`. Its runs take `origin/master` in before their first wave, and so do ours. Both change `checks.yml`, the guide, `AGENTS.md`, `NOTICE`, `routes.py`, `skills/heal/SKILL.md` and the website: whoever merges second keeps both. Ours stay out of `skills/execute/SKILL.md`, `playbooks/` and the text about issues. The lead tells the factory chat each merge, and after 02.1 the shape of the note in `leads/`, which its 07.7 has to carry.

**The owner's steps, each on the border of a part**
- *After 02.1:* the approval in Orca. The lead shows the list that Orca prints, and passes the fingerprint on only after the owner's yes. Orca's help says that the fingerprint is bound to the plugin, its version, its files and its access, and also that later edits of the code run without asking. 02.2 changes the version and 02.3 the files, so the lead expects to be asked again after each, and at the going live. It never passes on a yes that was given to another fingerprint.
- *After 02.2:* the merge.
- *After 02.3:* the look, the text to Orca, and the merge of the line that moves the pin.
- *After 02.4 and 02.5:* the look.
- *After 02.6:* the merge, and later the Linux PC.
- *After 02.7:* the second merge of such a line. If 02.7 falls away, this comes after 02.4.

No step is needed before the first part.

**The lead's own work, not a task**
- The trials, and the four checks that no project check runs yet, after each run of 02.2 and 02.3: `npm run types`, `npm run check` and `npm test` in `orca-ui`, and `orca plugin test orca`.
- After 02.2: the line `Pull requests:` in the `status.md` of the 13 closed heals, from `research/heal-pull-requests.md`, in the documents of both repositories. First `git status` there: a file that another session has changed is not touched. The open heal of Plasma writes its own at its close.
- The text to Orca, as 02.3 says.
- Issues: the removal of `apex panel`, with the text in `commands/wave.py` that says the sidebar reads it; the place over the message box, linked with the asking at Orca; tests in a workflow for the design plugin. Issues 135 and 105 are closed when the owner has seen the page live.
- Going live: the change of the pin, at a moment agreed with the factory chat, when `apex wave list --open` prints nothing in any project. A refusal is never gone around. The change is a pull request of one line in the owner's settings repository, and the owner merges it, as the last two of that kind.

**Shapes weighed**
- *Who works out the picture.* A daemon that keeps it ready, or functions called by the plugin's worker. The functions. A daemon comes with the factory phase, and these files move into it unchanged.
- *How "Waits for you" is known.* A mark that Apex writes and removes, or facts read each time. The facts: a council broke the mark in nine ways, and a fact goes away by itself.

**One owner for each piece of state**

| State | Who writes it |
|---|---|
| Runs, plans, audit | the commands of today. The reader never writes |
| Which chat leads a phase | `apex stage` in `leads/`, and the run in its own file. The newer one counts |
| The prices | `data/prices.json` |
| The pull requests of a heal | who closes the heal, in one line |
| The last picture, and what an agent did last | the plugin's worker, in memory |
| What is open or chosen on the page | the page |
| Which cards a chat was shown | the names of the pages in that chat's folder |
| What an agent did, in one sentence | that agent, as `did` in its report |

**Gaps filled, for the post-mortem to check**
- *While the lead shows the branch, it stands in the place of the installed sidebar.* Both have the same name in Orca. The lead puts the installed one back when the look is over.
- *The consent window reads the keys itself* and no longer uses `gum`: `gum` always draws the yes first, and the approved drawing has the no first. The letter y alone no longer approves.
- *Two facts of the consent window that the drawing's sample did not have* stay on it, under the command in the same two columns, and only when they are not empty: what changes, and the folder.
- *The decision page still copies JSON.* The drawing's short text was a sample. It does not move forward by itself. A picture belongs to the option that its caption names, or else to the one at its place.
- *A pull request without a review gate is never called the owner's,* because nothing says so.
- *A heal with runs on this PC opens like a phase,* also when it is closed.
- *A card's page is made by a new command, `apex card`,* and the drawing is inside the page.
- *A given-up agent* counts as stopped when its run says `stopped`, a Gemini seat at its usage limit included. Else it failed.
- *"Paused"* is drawn and tested with sample data only. Nothing writes it before the new loop.
- *The settled page holds names of real work.* No committed file takes them over.
- *The security review.* 02.2 changes a workflow and lets the reader handle two answers that hold the text of chats, `orca agent read` and `orca agent list`; two small functions in `lead.ts` cut them down where they come in. 02.6 decides what may run on something live. Both paths are protected, so the answer has to be yes.

**What the two reviews changed, and what the check of their points added.** All points of `postmortem.md` and `research/plan-review-gemini.md` hold in the code and are taken in, with the choices of `research/plan-answers.md`. Three of them needed one step more than was asked:
- The text "owner merges" is not in what `gh pr list --json` gives (looked at on a real pull request). It comes with one GraphQL request.
- Finding Chrome on Windows is not enough for the browser test of the decision page: `playwright-core` is on no path where it looks on this PC. The lead installs it in a scratch folder first.
- Asking `apex wave list` less often was not enough to be sure of one second. A reading no longer waits for any program.

**Approved UI.** `demo/settled/sidebar.html` (23 states) is built in 02.3, `chat-cards.html` in 02.4, `decision-page.html` in 02.5, `consent-window.html` in 02.6. `bar.html` is approved and not built here.

## Rules for every task
Each part's plan points here.
- Never decide because nobody answers. When a message says that no one coordinates the run, or that you should decide yourself, do not: end with the reply line `question` and the question in your report (danitrrga/apex issue 139).
- Read `context.md`, the plan of your part and the `AGENTS.md` of the repository first. The evidence is in `research/`: `panel-shape.md` for the data, `waits-for-you.md` for the orchestrator's line, `claim-check.md` for what was tried.
- Commit after each step that is green, not only at the end of the task. This PC runs on battery and may be cut off, and only a commit survives that.
- A settled page is the reference and is never edited. Look at each state and each width, dark and light, before you hand in.
- No name of a real person, project or phase in a committed file. Samples use invented names, and `example/project`.
- TypeScript here runs in Node without a build: types that can be stripped, imports in `orca/src/reader/` that end in `.ts`, only `node:` and relative imports there.
- The reader writes nothing. No text of a chat, a question or a transcript leaves the function that reads it. Two answers of Orca hold such text: `orca agent read` and `orca agent list`.
- Programs are started by their full path, never by a bare name in the folder of a project, as `orca/src/run.ts` does.
- Tests: few, each of something a person would see break, seen red first. A rule with many cases is one table. Nothing waits for a clock: the time is given to the function. What a type or the bundle check forbids is no test.
- No test reads the real home, the real Orca or the real GitHub.
- On the owner's PC run only single test files, each under 30 seconds. Whole suites run in the checks on GitHub.
- `orca-ui` needs `npm ci` once in each worktree. `package.json` and its lock change in 02.2, task 1, and nowhere else.

## Size
Normal and five parts, as `premortem.md` says. Seven tasks stand here, one over the band of six, because each one stands for a folder and a close reads exactly one folder: the two small pull requests that the owner's decisions ask for, first and last, need their own. The five pieces that the owner reviews are unchanged, so those two carry the number of the piece they belong to.

Three agents: 02.1, 02.5 and 02.6 work in three repositories and could run at once. The lead starts at most two at a time.
