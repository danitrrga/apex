---
{
  "size": {"tag": "normal", "parts": 1, "agents": 3},
  "criteria": [
    {"id": "C1", "text": "Each state of `sidebar.html` matches at each width of its manifest, pixel-level.", "measure": "The owner's review of each state beside the page: 23 states at 340, 280 and 520 px, two of them in light. The preview shows the same data as the settled page."},
    {"id": "C2", "text": "In the real Orca the page shows the real work: the factory phase from the main checkout, the clean-up with its 24 pieces that have a run here, opened from its row in the list of the heals, an older phase without a run here, and the list with the heals. With something waiting or failed, the owner finds where within two seconds, and one click leads there.", "measure": "The lead opens the page in Orca from this branch, and the owner looks at each of the four at 340 px, and at one of them at 280 and 520 px and in light. They say where something waits; one `no` fails this."},
    {"id": "C3", "text": "When nothing can be read, the last picture stays and says `no news` with its age. When one source is silent, only what rests on it stays away. The sidebar slows nothing down.", "measure": "`orca plugin test orca` exits 0 with both cases: nothing read, and GitHub silent while a question is open. On the clean-up (24 pieces, about 210 agents) a reading takes under 1.0 s, a picture sent to the page is under 256 KiB (the limit of Orca), and drawing it again keeps the place where the owner scrolled."},
    {"id": "C4", "text": "The old sidebar is gone, with its buttons, its keys and its texts, and what is written about the sidebar is true.", "measure": "`git grep -n -E 'sidebar\\.action|PrsView|PlanView|WaveView|ActivityView'` in the whole repository finds nothing. The README, the guide, `AGENTS.md`, `NOTICE`, the help line of `apex panel` and the website name what the new page shows. `python3 tests/test_agent_guide.py` and `python3 tests/test_panel.py` exit 0: `apex panel` still works for the factory phase."},
    {"id": "C5", "text": "Orca is asked for a place over the message box, in words the owner has read.", "measure": "`research/orca-place.md` of the phase holds the text and the day of the owner's yes to it. An issue in Apex links the place where it was sent. The review of this part does not end before."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 2,
      "type": "feature",
      "wave": 1,
      "files": ["orca/src/worker.ts", "orca/src/worker.test.ts", "orca/src/protocol.ts", "orca/src/run.ts", "orca/src/run.test.ts", "orca/src/live.ts", "orca/src/live.test.ts"],
      "depends_on": [],
      "tests": [
        {"run": "orca plugin test orca", "measures": "that the last picture stays with its age when a reading fails, where a click on an agent leads, and what the chip in the status bar says", "red": "on today's code: `picture after a failed reading = null, want the last one, 40 s old`; with one silent source taken for all: `page while GitHub is silent = no news, want waits for you`; with the unit looked for in the newest run only: `a click on T1 of 07.1 opened 07.2-T1, want 07.1-T1`"}
      ],
      "size": "big",
      "ui": false
    },
    {
      "id": "T2",
      "part": 2,
      "type": "feature",
      "wave": 2,
      "files": ["orca-ui/src/", "orca-ui/preview/", "orca-ui/tsconfig.json"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "node orca-ui/test.mjs words", "measures": "the times, the money, the short goals, and the one word that says how a phase is, as a person reads them", "red": "with a day counted in hours: `188000 seconds = 52h 13m, want 2d 4h`; with a closed phase looked at first: `closed, #143 is yours = Finished, want Waits for you`; with the other two waits left without words: `a part in its review = nothing, want 07.2 is ready to look at`"}
      ],
      "size": "big",
      "ui": true
    },
    {
      "id": "T3",
      "part": 2,
      "type": "feature",
      "wave": 3,
      "files": ["orca-ui/src/Phase.tsx", "orca-ui/src/Steps.tsx", "orca-ui/src/Waves.tsx", "orca-ui/src/Agents.tsx", "orca-ui/src/phase.css", "orca-ui/src/room.ts", "orca-ui/src/room.test.ts"],
      "depends_on": ["T2"],
      "tests": [
        {"run": "node orca-ui/test.mjs room", "measures": "that at every width of the page each hard case fits, and that a hidden step that waits is not lost", "red": "with the ends of the row left without marks: `33 steps at 280 px, step 4 waits: mark at the left end = none, want waits`"}
      ],
      "size": "big",
      "ui": true
    },
    {
      "id": "T4",
      "part": 2,
      "type": "feature",
      "wave": 3,
      "files": ["orca-ui/src/Merge.tsx", "orca-ui/src/Happened.tsx", "orca-ui/src/merge.css"],
      "depends_on": ["T2"],
      "tests": [],
      "size": "normal",
      "ui": true
    },
    {
      "id": "T5",
      "part": 2,
      "type": "feature",
      "wave": 3,
      "files": ["orca-ui/src/List.tsx", "orca-ui/src/Heals.tsx", "orca-ui/src/list.css"],
      "depends_on": ["T2"],
      "tests": [],
      "size": "normal",
      "ui": true
    },
    {
      "id": "T6",
      "part": 2,
      "type": "feature",
      "wave": 4,
      "files": ["orca-ui/src/", "orca-ui/preview/", "orca/src/", "orca/panel/", "docs/agent-guide.md", "README.md", "AGENTS.md", "NOTICE", "skills/heal/SKILL.md", "templates/heal/status.md", "lib/apex/routes.py", "orca-ui/tsconfig.json", "apps/webpage/src/"],
      "depends_on": ["T1", "T3", "T4", "T5"],
      "tests": [],
      "size": "big",
      "ui": true,
      "review": "blocking"
    }
  ],
  "security_review": false,
  "not_built": [
    {"what": "Buttons to arm, check again or merge a pull request", "why": "The owner's decision. A click opens the pull request."},
    {"what": "The text of a question, and an answer button", "why": "The owner's decision: the chat is beside it."},
    {"what": "The bar over the message box", "why": "Orca has no place for it. This part asks Orca for one (its fifth criterion). It is built when the place is there."},
    {"what": "Tests of single components, and a test that compares pictures", "why": "The types hold the data, and the owner looks at each state. A fault that comes back twice would bring one."},
    {"what": "A version for the other host", "why": "It has no place for a panel today. `host.ts` with its seven functions is all that it would replace."},
    {"what": "The price over time, why an agent stopped, and accepted goals", "why": "The page has their places and leaves them out while the value is empty."}
  ],
  "later": []
}
---

## Goal
The sidebar gets its approved look: the whole phase at one glance, what waits and where, the way to other phases, and the history of the heals. The old four tabs go.

## Approach
Read `## Rules for every task` in `../plan.md` first. The reference is `../demo/settled/sidebar.html`. The data comes from the reader of 02.2, in the shape of `../research/panel-shape.md`.

This part carries out the decisions on the look, the menu of the subphases, the goals, "Idle", the map, the orchestrator's line, the click on an agent, the way to other phases, the small mark for a state and "no buttons".

**What to take from the settled page.** It has 23 states; `price` and `merge-yours` came last, and in `heals` the open row begins with "Its 33 pieces". The prototype's own files are only on the owner's PC, and no worktree has them. The page holds all of it as readable text: the style sheet in the element `#css12`, and the code in the last `<script>`. Its first line is the data (`const D=`), then come the icons (`I`) and the drawing functions, and at the end the table `ST` that says which data and which open parts each state has. Later style rules win over earlier ones with the same name: rounds 6 to 10 are still in it, so take what the drawn page really uses. Take over the values and the way things are worked out. Do not take the building of the whole page as one text, the fixed time zone, the milestone name written into the list of heals, or the names in the data.

**Two shapes for the page.** One component that draws the whole page from a state object, as the prototype does, or a component for each block, with what is open kept once in `Page.tsx`. The second: a new picture every few seconds then changes only what changed, and the place in the list and the open parts stay.

**What the drawing does at its limits** is part of the look, and easily missed in the code. Each line stands in the task that builds it, with its number from the page.

**What waits for the owner** is said in the same way everywhere. The word on top and the orchestrator's line come from one function in `words.ts`, in this order: no news, waits for you (an open question, a prompt, a pull request that is theirs, a plan that is ready, a part in its review), paused, idle, stopped, finished, then what works. So a closed phase with a pull request that is the owner's says "Waits for you" and not "Finished".

**One owner for each piece of state:** the picture belongs to the worker; what is open, chosen or typed belongs to `Page.tsx` and is kept for each phase while the panel lives; the last tool call of an agent belongs to `live.ts` in the worker.

**Everything opens the same way:** a tab that runs into its panel. The corners of cards that lie in each other are 18, 13 and 9 px. A state is one small mark: yellow dot for waiting, red diamond for failed. An icon, a badge or a row is never recoloured. The one place where it is painted is a block or a tick too small for a mark, as the settled page does.

### T1: the worker
- It calls the reader with one home, the main checkout of the project in view (`checkout` of the reader finds it), as `at` the folder of the workspace, and as `roots` the local repositories that `project.list` gives. The answers of the programs come from `run.ts`, which gets `git` and Orca's own command line (found beside the running program, as `openPanel` does today) beside `apex` and `gh`.
- Every 5 seconds and after an event of Orca, one reading at a time. How often each program is asked stands in the reader. When the reading itself fails, the last picture stays, with the time since when. When one source is silent, the picture goes out without what rests on it, and `silent` names it. A workspace without an Apex project says so; a refusal of a program is not taken for that.
- `protocol.ts`: `sidebar.get`, `sidebar.item` (another row, by its id: a phase, or a heal with runs here, open or closed), `sidebar.refresh`, `sidebar.open` (an agent, the lead, or the report of a finished agent), and the event `sidebar.changed`. `sidebar.focus` and `sidebar.action` go, with the function `act`.
- A click on an agent: its own tab, by the terminal that Orca names for its workspace, else the workspace. An agent that is done has no workspace any more: its report opens in an editor tab, in the way that the first trial showed to work (`editor.open` or `orca file open`; the report lies under the git folder of the main checkout, `../research/trials.md`). If neither way opens such a file, the click opens the pull request of its subphase, and without one a line says that there is nothing to open. The lead: the workspace of its chat. The place of each agent comes from `places` of the reader, never from the newest run.
- `live.ts`: the last tool call in words, the last three, and the ticks of the last five minutes of each agent, as today's worker hears them. They go to the page beside the picture.
- The chip in the status bar: `apex`, the phase, how many work, and whether something waits for the owner. It is hidden without a project.
- What is sent is under 256 KiB: only the items of `active` and `view`, and the one that was asked for.

### T2: the ground of the page
- `host.ts`: the seven functions, and nothing else speaks to Orca: hear of a new picture, load another item, refresh, open an agent, open a report, open a link, know the theme.
- `words.ts`: the one word for how a phase is (the order above), the orchestrator's line ("07.2 asks", "#143 is yours", "The plan is ready" at the stop before the building, "07.2 is ready to look at" for a part in its review (from the newest `stage` event with a `part`, since a part has only its `state`), "07.2 wave 2 of 3", "Stopped" and nothing more when no reason is known), the words for states, times (`3m`, `6h 3m`, `2d 4h`), money, the short form of a goal (up to the first full stop, colon or ", and"). Times of the day are those of the owner's computer. `words.test.ts` is one table of these. **The name of an agent:** one of the plan has its `title`, with a capital at the start. A review or a repair has only the name of its unit there ("r1-sec", "fix-1"), which is never shown. Its name comes from `role`, and the `n` of its step is said only when the part has more than one step of that kind: "Review", "Review 2", "Security review", "Check the findings", "Fix the findings", "Repair 2". Two reviewers in one step are "First review" and "Second review".
- `parts.tsx`: the tile of an agent (icon for its kind, colour for its work), the mark, the badge of the model, the tab that runs into its panel, the row of ticks, the moving sign of five by five dots for an agent at work (it stands still when the system asks for less motion), and the small text that appears on pointing: title, kind and model, state with its times, result, price, and what it waits for. Pointing at an agent marks the same agent in the map and in the clock. `styles.css`: colours for dark and light, the fonts from the two packages, type and corners.
- `Head.tsx`: the dial of the milestone, the name that opens the list, the state on the right, other phases at work, the orchestrator's line. `Page.tsx` puts the blocks in order and says what each gets. It also has the states without a picture: reading, no project here, and an Apex that is newer than the page, and the line `No news from Apex for 14m` over the last picture, only when nothing could be read.
- `from-settled.mjs <settled page>` reads the data of the settled page and writes it in the shape of the reader: with `--out dist/settled.js` as it is, for comparing and never committed (`dist/` is ignored by git), and with `--neutral` as `cases.json` with invented names, at most 200 KB, for the preview and the tests. The settled page holds names of real work, so its data never goes into a committed file.
- `preview.tsx` draws any state at any width in both themes, from either file. With `?look=all` it draws all states at 280, 340 and 520 px and lists what leaves its block, touches its neighbour, or is a tab that does not sit on its panel. The prototype had such a check, and it found most faults.
- `tsconfig.json` takes in `src` and `preview`, and leaves the old files out by name until the last task deletes them.
- The four blocks of the tasks after this one are named in `Page.tsx` and stand as empty components in their files, `Phase.tsx`, `Merge.tsx`, `Happened.tsx` and `List.tsx`, so that three agents can fill them at once. In `orca-ui/src/` this task writes only the files that it names here, and it deletes no old one.

### T3: the phase
- The two numbers with the counts, the time, and the price that opens by kind of work (state `price`), with its text word for word: "The public list price, the orchestrator included. Gemini's work is not counted." The bars over time above it stay away while `cost.series` is empty. When nothing works and a pull request is the owner's, the counts say "waits for the merge" (state `merge-yours`). Where the price of the leading chat is not known (`cost.by.lead` is `null`, always so for a heal), the text says "The public list price of the agents. Gemini's work is not counted.", because the other sentence would not be true.
- The menu of the subphases: a row of equal steps, each with its number, how many agents are done, and the agents by wave. Pointing at a step, or reaching it with the keyboard, reads its name in the line below. With more steps than fit, the row slides, and its ends say how many more and carry the mark of a hidden step that waits or failed.
- The line below the menu: the name of the open subphase and how it stands ("waits", "1 failed", "3 working", "#140 merged", "#143 is yours", "7 tasks").
- The map of the waves from left to right, the open wave as a tab into its agents, and the agents: title, what it does, state, time, price, its signs of life, and the last three steps when it is open.
- A wave with more than five agents has small rows for those that work, are done or come. With more than eight, six are shown and a line says how many more, "all working". What waits, failed or is silent stands first.
- Waves that do not fit are folded into one tile at the left ("done") or right ("to come") with their number. A click on it lists them, at most seven, then "3 earlier".
- `Silent` in place of the moving sign when an agent at work gave no sign for 15 minutes, with "Nothing for 17m".
- `room.ts` works out what fits where: which steps are shown, how many columns a wave of sixteen takes, what is folded. It knows only numbers. `room.test.ts` is a table over the widths and the hard cases: 1, 4 and 33 subphases, 1 and 16 agents, five rounds of review.
- A phase without subphases has the map with Plan, Build, Review and Merge, as drawn. These follow the stage of the phase:

| Stage | Plan | Review | Merge |
|---|---|---|---|
| up to `postmortem` | now | to come | to come |
| `executing` | done | to come | to come |
| `reviewing`, `phase-review` | done | now | to come |
| `closed` | done | done | done, or now while its pull request is open |

- Where agents have no known start or end, the page leaves the time out and closes the gap.

### T4: the merge and what happened
- "Before the merge" or "The merge": the goals with their number, the marks only once the phase was judged; a click opens the short lines and a second click the whole text of one. Checks, commits and findings only where they are known. The pull request of the open subphase, and above it each other one of the phase that is the owner's, which is shown also when the open subphase has none. One that is theirs says "yours to merge" and has the small mark (state `merge-yours`); any other says open or merged. A click opens it on GitHub.
- "What happened": the clock with a line for each agent and its dots. A pause of more than 25 minutes is folded. An agent that waits or is silent has a dotted yellow line up to now, one that failed a small cross at its end, and "now" is a dot on a line at the right. With more than seven lines side by side the clock becomes bars, coloured by kind of work. Under it the time it began, the number of steps and the end, and the four newest events.
- An agent without dots (Gemini) is a plain line. Without any known time there is no clock, only the events.

### T5: the list
- The milestones as cards that slide: name, how many of its phases are done, and a small bar for each phase in the colour of its state. The two sides Phases and Heals with their numbers, and the search.
- On the side of the phases, first the open phase's own subphases ("In <name>", "31 of 33"), what waits or failed on top. Then the groups At work, Open and Done. Each shows six rows and "Show 27 more"; a search shows all that match, or "No phase with that name".
- A row has its mark, day and price where they are known. A click loads that item through `host.ts` and closes the list.
- The heals: one line for each, one dot for each merged repair on the same days, and its pull requests when it is open: six and "17 earlier", its day and its price below. A heal without known pull requests says "closed" and, open, "Its record names no pull request."
- **A heal opens like a phase.** When it has runs on this PC (`pieces`), its open row begins with the number of those that have one ("Its 33 pieces" as drawn, "Its 24 pieces" for the real clean-up) and an arrow (state `heals`), and a click shows it on the page with its pieces as subphases. Without runs here that row is not there.
- A milestone without a name shows its number alone. The number of a milestone, a phase or a heal is its `num`: an id begins with its project and is never shown or taken apart.
- The name of a project stands nowhere, with one exception: two rows with the same `num` and `name` in two projects. Then it stands with them, if the row as drawn holds it without a change, else it is left out. With the one home of this part that cannot happen. Several projects bring nothing else: which phase stands on top, and how one reaches the others, is as drawn.

### T6: joined, and the old one out
- Join the blocks, walk through all states at all widths, and build the bundle into `orca/panel/`.
- **What T2 to T5 left for the one who joins,** decided by the lead:
  - One function says which subphase is open, for the map, the merge and the clock: the one that was chosen, else the one with a question, else the one the lead is at, else one with a failure or work, else that of a pull request of the owner's, else the first that is not done, else the last. It stands in one file, and `shownPart` in `Merge.tsx` goes.
  - Two or more reviewers in one step are "First review", "Second review", up to "Fifth review", never with the number of the step. The number stands on the step itself.
  - A price that is not known is left out with its place, no `$0` and no dash. `$0` never shows for a price nobody knows.
  - The checks of a merged pull request are not known, so the line stays away there. That is a difference from the state `finished`, and it is right.
  - A failed agent without a reason shows no line under it.
  - `from-settled.mjs` gives the preview exactly what the settled page shows, so that a difference that is left is one of the page: no pull request that the state does not have, findings counted as there, the dots sampled over the whole life of an agent as `money.ts` does, no last steps where the state has none, and the first goal open in the state `goals`.
  - A click that opens nothing is said in one place, by `Page.tsx`.
- Delete the four old views, the old preview data, `model.ts` with its test and `fixture.ts`; what the worker still needs of them is in `live.ts` or the reader.
- The keyboard: everything that can be clicked can be reached with Tab and pressed with Enter or space, and Escape closes the list. The number and letter keys of the old tabs go.
- The texts: the guide where it describes the folders, the Orca plugin and `apex panel` (which is no longer what the sidebar reads, and stays), the README, the layout in `AGENTS.md`, the page `watch-it-in-orca.md`, and the sentence about `apex panel` in `commands.md`. Also the help line of `apex panel` in `routes.py` ("what the Orca sidebar shows"), and the first lines of `Window.astro`, which name `WaveView.tsx`. `panel.py` itself stays as it is; its own text goes when it goes.
- `NOTICE`: the two Geist fonts, SIL Open Font License 1.1, and where its text is. The credits to marshal-factory-v2 name five files that are deleted here: they move, with the `referent:` line, to the files that took the code over, and go where nothing of it is left.
- `tsconfig.json`: the names of the old files go.
- `skills/heal/SKILL.md`, step 8, one half sentence more, from the security review of 02.2: a merged pull request of a repository that is not public is not named in that line, because the documents may be public; the text says how many there were. The template and the guide say the same.
- `orca/src/reader/main.ts` takes the filter of the `PATH` and the lookup of a program from `orca/src/run.ts` instead of its own copy, so that a rule about safety stands in one place.
- Three small points of the reader, from its review, each with one row in its test: a program that failed is due again after 30 seconds, whatever its interval is (a laptop that wakes has no network for a moment, and pull requests would be gone for ten minutes); in a phase or part that was cancelled, a planned agent that never ran is not shown as done; an agent whose first try was another program's keeps the dots of its Claude try.
- With data of the hard cases, and then with the real picture of two phases through `main.ts`, look at the page in Orca (`orca plugin shot`).

Done when all states match, `npm run check` says that the bundle is fresh, `npm test`, `npm run types` and `orca plugin test orca` pass, and `pnpm docs-check` of the website is left to the checks.

**The text to Orca** belongs to this part and its review waits for it. The lead writes it into `../research/orca-place.md`: what is missing (a place over the message box of a chat, in which a plugin shows a line of its own and can change it), what it would be for, a picture of `bar.html` with invented names, and the open pull request 48817 that comes closest. The owner reads it with the page, since it goes out under their name. After their yes the lead sends it and links it in an issue.

**How the owner looks at it.** The lead loads the plugin from this branch (Orca may ask for its approval once more, `../plan.md`), and opens the four real items of the second criterion one after the other. The preview beside the settled page is for the states that no real phase has now.

## Size
Normal, six tasks, three side by side. T2 needs nothing from T1: it waits for it only because the factory phase has two builders at work and no more than three may run on this PC at once. This is the largest part. The last task lists folders because it joins and deletes in them, and no other task runs beside it. In `orca/src/` it touches the three old files that it deletes, and on the website the three that the text names.
