---
{
  "size": {"tag": "normal", "parts": 1, "agents": 2},
  "criteria": [
    {"id": "C1", "text": "Each state of `chat-cards.html` matches at each width of its manifest, pixel-level.", "measure": "The owner's review of each of the 16 states (the eleven cards, one open, two at their limits, two in light) beside the page, at 840, 1016 and 420 px. The pages come from `python3 tests/test_card_page.py --pages <folder>`, and the lead shows the eleven cards in its chat, dark, and two of them after the chat was set to light."},
    {"id": "C2", "text": "The cards come at the turns the orchestrator takes anyway, with true numbers, never twice, and cost no extra turn.", "measure": "In the first real run after this part is live, the lead shows each card that happens and none makes a turn of its own. The agents and states are those of the run's `state.json`, the checks are those of `apex pr status`. The price of a part is the sum that `apex wave cost --phase <part>` gives for its workers, typed in the repository where it was built. The price of a finished phase is the total of `apex wave cost`, typed in the repository that holds its documents, plus the workers it gives in each other repository where the phase was built. A value nobody knows is left out. One wrong number, or one card shown twice, fails this."},
    {"id": "C3", "text": "The owner reads what each wave did, in plain words, and a click shows what each agent did.", "measure": "On the first real part after this one is live, each agent that is done has its sentence, each finished wave has a name and a sentence, and the owner says that they understand them without opening a file. An agent whose report has no sentence shows its title alone, with no gap."},
    {"id": "C4", "text": "Everything around the cards goes on as before: a chat outside Orca, Codex, Antigravity, a plain terminal, and the reports of agents that know nothing of the new sentence.", "measure": "`python3 tests/test_card_page.py` exits 0 with its case without `ORCA_CHAT_SCRATCH_DIR`: exit 0, nothing on stdout, one line on stderr, no file. `python3 tests/test_harness_neutral.py`, `tests/test_wave_report.py` and `tests/test_panel.py` exit 0. `git diff --stat` of the part names nothing in `lib/apex/execute/` but `cost.py`, and not `lib/apex/commands/panel.py`."},
    {"id": "C5", "text": "The price of a piece of work holds only that work, also when Orca gave the same folder to another one before or after it (danitrrga/apex issue 143).", "measure": "`python3 tests/test_cost_workers.py` exits 0 with a folder that holds the transcripts of two runs. On this PC, `apex wave cost` for phase v2/23 of Plasma, whose folders were used again by piece 23 of the clean-up, gives $9.87 for its executors and $16.72 for all workers (today $12.50 and $27.56). The workers of 07.1 of the factory phase stay at $12.52. One amount off by more than a cent fails this."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 3,
      "type": "feature",
      "wave": 1,
      "files": ["lib/apex/execute/cost.py", "tests/test_cost_workers.py", "lib/apex/cards.py", "tests/test_card.py", "tests/card_samples.json"],
      "depends_on": [],
      "tests": [
        {"run": "python3 tests/test_cost_workers.py", "measures": "the dollars of an agent whose folder holds the transcripts of two runs, in each of the two", "red": "on today's code: `the same folder in two runs: got $6.00 and $6.00, want $4.00 and $2.00`"},
        {"run": "python3 tests/test_card.py", "measures": "what a person reads on the cards of a toy part while it is built, when it is built, when it asks and when it fails or stops, and that no text of a question is in it", "red": "with an agent at work without a time: `time of a part at work = none, want 12m`; with a missing transcript counted as nothing: `price of 01.1 with one transcript missing = $4.00, want none`; with a second try counted again: `agents of 01.1 = 4, want 3`; with the times of two agents side by side added: `time of wave 1 = 20m, want 12m`; with an open question alone taken as asking: `an agent that went on by itself = asking, want working`; with a live run taken as stopped: `stop, on a run that lives = a card, want none`; for a phase without subphases: `title = 01-alpha is built, want Alpha is built`"}
      ],
      "size": "big",
      "ui": false
    },
    {
      "id": "T2",
      "part": 3,
      "type": "feature",
      "wave": 2,
      "files": ["lib/apex/commands/card.py", "lib/apex/routes.py", "templates/card.html", "tests/test_card_page.py", "docs/agent-guide.md", "apps/webpage/src/content/docs/apex/commands.md"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "python3 tests/test_card_page.py", "measures": "that a card is shown once and again only when there is something new, that a title cannot break the page, that the words of the lead reach their wave, and what happens without a chat of Orca", "red": "with nothing remembered: `a second call with no new wave = a card, want nothing`; with a title put into the page as it is: `a title with </script> ends the page's data`; with the whole path in the line for Orca: `file = <folder>/apex-01.1-built-....html, want the bare name`; with the missing folder taken as a fault: `without a chat of Orca: exit 1, want 0`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T3",
      "part": 3,
      "type": "feature",
      "wave": 3,
      "files": ["lib/apex/cards.py", "tests/test_card.py"],
      "depends_on": ["T1", "T2"],
      "tests": [
        {"run": "python3 tests/test_card.py", "measures": "what a person reads on the cards of a plan, a pull request, a finished phase and a finished clean-up", "red": "with the words of the gate alone: `merge, for #7 with no review yet = a card, want none`; with goals that nobody judged counted: `finished = 0 of 5 goals are met, want 5 goals`; with a change that nobody had to read: `merged = #7, read by 0 reviewers, want #7`; with the chats of the repository where the command is typed: `price of the phase = $4.00, want $10.00`; with a chat that cannot be read left out of the sum: `price of the phase = $4.00, want none`; with only the runs that name the folder of the clean-up: `pieces = 1, want 2`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T4",
      "part": 3,
      "type": "feature",
      "wave": 4,
      "files": ["templates/card.html", "NOTICE"],
      "depends_on": ["T2"],
      "tests": [],
      "size": "normal",
      "ui": true,
      "review": "blocking"
    },
    {
      "id": "T5",
      "part": 3,
      "type": "feature",
      "wave": 5,
      "files": ["agents/executor.md", "skills/execute/references/executing.md", "skills/execute/references/phase-review.md", "skills/execute/references/closing.md", "skills/premortem/references/stop.md", "skills/heal/SKILL.md", "tests/test_skill_descriptions.py"],
      "depends_on": ["T2", "T3", "T4"],
      "tests": [
        {"run": "python3 tests/test_skill_descriptions.py", "measures": "that every card a skill asks for is one the command has, and that every card of the command is asked for somewhere, so that none is never seen", "red": "with a card that the command does not have: `executing.md asks for apex card done, the command has no such card`; with a card left out of the texts: `no skill asks for apex card heal`"}
      ],
      "size": "small",
      "ui": false
    }
  ],
  "not_built": [
    {"what": "A card for each wave right away", "why": "Each would cost a turn of the orchestrator. The owner chose one card at a turn that comes anyway."},
    {"what": "A card that changes after it was shown", "why": "Orca has no way for it. The sidebar is the place that moves."},
    {"what": "A card written by the orchestrator itself", "why": "A page of 40 KB written by a model at each turn costs more than the whole command and is wrong sooner or later."},
    {"what": "A place that keeps the words the lead gave a wave", "why": "It would be one more piece of state for four short lines. The lead gives them again with the next card. Words that differ from card to card, and annoy the owner, would bring it."},
    {"what": "A check of the new sentence in the report of an agent", "why": "A report without it is as good as before, and no finished task may fail over a sentence. Many reports without one would bring a reminder in the brief."},
    {"what": "The reason of a stop or a failure read out of a run's text", "why": "The text is written for the lead and can hold the words of a question. Only two known endings get words, the lead writes the rest under the card."},
    {"what": "New prices for phases that are closed", "why": "The amounts in `research/cost.json` are records of what was read then, and they stay as they are. Only what is worked out from now on has the repair."}
  ],
  "later": []
}
---

## Goal
In the chat of a run the owner sees what is built and what each wave did, what needs them and what is finished, in the look of the sidebar, and not as raw lines.

## Approach
Read `## Rules for every task` in `../plan.md` first. The reference is `../demo/settled/chat-cards.html`, 16 states. This part carries out two decisions of `context.md`: "In the chat, finished waves show as one card" (when a card comes) and "The cards in the chat get more to read and stay low" (the eleven cards and their look).

**What makes the page of a card.** Apex is Python and needs no Node, so a command does it: `apex card`. It reads the run files, puts the facts as JSON into `templates/card.html`, writes the page into the folder of the chat and prints the one line that shows it. The drawing is a small script inside the page. A card costs the orchestrator one short command and one line of its reply.

**Shapes weighed.**
- *Who gives the facts.* The reader in TypeScript, so that they are worked out once, or the command. The command: with the reader a chat would need Node, which Apex does not ask for today. When Apex is TypeScript, the factory phase ports it and can use the reader.
- *Who writes the words and numbers.* The page from raw values, or the command, ready to draw. The command: then a test in Python reads what a person reads, and the page only draws.

**One place knows the host.** The card is a plain page made from data: `card.page(facts)` and `templates/card.html` hold nothing of Orca but the name of one colour they may read. One function in `commands/card.py`, `show(page, name, title)`, holds all the rest: the variable `ORCA_CHAT_SCRATCH_DIR`, whether the page was shown before, writing it, and the line `::orca-visual{...}`. The texts of the skills say which card to show and to put the printed line into the reply, and never name Orca, the folder or the form of that line. So another host, T3 Code for example, later needs one more way in that function and no change of a card, a fact or a text. Nothing for another host is built here.

**Which cards a chat was shown.** Kept in the name of the page in the chat's own folder, so there is no new file of state. The name ends in a short hash of what the card is about (the table in T2). When a page of that name is there, the card was shown, and nothing is printed. A new chat starts with none.

**What the code says about the recommendations of `../research/cards-input.md`.**

| Recommendation | The code |
|---|---|
| `did` in the report of an agent, and the form of the report takes it | There is no form to change. `report.py` reads only the keys it needs and passes over the others, and the run keeps the whole file. Only the text in `agents/executor.md` changes |
| The lead "has just read what the wave did" | It has not. A run sends it one line at its end, and `apex wave --facts` does not say what a task did. So the command prints that itself, for a wave that needs words (T2) |
| Facts from `apex wave list --json` | It leaves out start, worktree and report of an agent. The command reads the `state.json` of the runs, through `state.run_states` |
| Prices from `apex wave cost` | It gives sums by role only, and counts a folder that Orca used twice as one (issue 143). T1 repairs that in `cost.py`, and the cards use the same function, so both show the same number |
| The end of an agent is the time of its report file | True. Nothing else writes it |
| "Usage limit" on the card of a stop | No file of a run says it. Only Orca's message to the lead does. So the lead says it with `--limit` |
| A pull request that is the owner's | `pr.decide` calls it theirs from its first minute, while the review still runs. `can_merge` of `panel.py` is right |

**Gaps filled, for the post-mortem to check.**
- `look` comes for a part with a page to look at (`ui: true`). A part that waits for the owner without one gets `built`, and the question in words.
- A phase without subphases has `finished` as one line, without the row of parts, because its waves were on `built` just before.
- A plan or a phase of more than eight parts stands in two rows of the same grid. The drawing has seven at most.
- `fail` is a run that ended without being done. `stop` is a run that was cut and can be resumed.
- An agent that failed and left no report has no time, and it hides the time of its wave and its part. Nobody knows when it ended.
- With no finding repaired, `merged` says nothing of findings. "0 of 6 repaired" reads like a fault, and the drawing has no words for it.
- The price of a finished phase is higher than the sum of its parts, because the lead's own work is in it.
- The wide widths are 840 and 1016 px, as in the new manifest. The 720 px of the first plan are gone.

**Approved UI.** `demo/settled/chat-cards.html`, built in T4.

The trial of one card in a real chat went well (`../research/trials.md`). Nothing holds this part up.

**Severity.** `cost.py` is part of the engine, so the pull request is high: two reviewers, then GitHub merges it by itself.

**The lead's own work, after the merge.** Tell the chat of the factory phase that a report may hold `did`, so that its new loop keeps the key and its port of this command knows of it, and that prices now have a window of time, which its port of `cost.py` needs too. Agents write the sentence only when the pin of Apex has moved, since a run takes the text of the installed Apex.

### T1: the facts of a card, and the price of a folder that was used twice
Two commits, the repair first. Its message ends with `Fixes danitrrga/apex#143`.

**The repair in `lib/apex/execute/cost.py`.** Orca gives the path of a removed worktree to later work, so the folder of its transcripts can hold two runs. `_folder_tokens` gets a window: `_folder_tokens(projects, worktree, since=None, until=None)`, and with `since` it sums what `_calls(file, since, False, until)` gives. `workers_cost` gives it the window of the run that had the worktree:
- from `started` of the run, not of the agent, which moves on while an agent waits for an answer;
- to the last write of the run's `state.json`. A run whose `state` is `active` has no end, whether it lives or was cut, since its agents may still work.
- A worktree is counted once for each run and no longer once for all of them (`seen`). A folder with no call in the window counts as not found, as an empty folder does today.

Tried on the 190 runs of this PC: no two windows of one folder overlap, and of $766 only $0.34 lies outside every window. The three repairs of 07.1 that shared one folder cost $2.07, $0.66 and $0.18, together the $2.91 of before. No run gave one folder to two agents, so nothing has to be shared out between agents.

`apex wave cost`, the close and the cards then show the same number. `apex panel` passes no window, so its price of a single agent stays as it is (`context.md` keeps `panel.py` unchanged until it goes). Prices already recorded in `research/cost.json` of closed phases stay as they are.

The transcripts of `tests/test_cost_workers.py` have no time today. Give their lines a `timestamp` inside their run. No expected amount changes.

**The facts: `lib/apex/cards.py`,** a file of its own beside the command, so that the test reads what a person reads and no page is needed. `card(kind, folder, now, words=None, limit=False, pr=None)` gives `(facts, about, missing)`: the facts below, the text that tells this card from others (T2 makes the hash of it), and the lines for waves that need words. It raises `Nothing(why)` when there is nothing to say yet (no wave is done, or all are, on `waves`), and `NotTrue(why)` when the card would be wrong (no run, a run that did not end `done` for `built`, a run that lives for `stop`, no open question for `ask`) or something cannot be read.

One table `KINDS` has all eleven kinds, each with its function. The kinds are the ids of the states in the settled page: `waves`, `built`, `merged`, `finished`, `heal`, `plan`, `ask`, `look`, `merge`, `fail`, `stop`. T1 writes `waves`, `built`, `look`, `ask`, `fail` and `stop`. The other five raise `NotTrue("not there yet")` until T3.

| Card | `about` holds |
|---|---|
| `waves` | the part, which waves are done, the words given |
| `built`, `look`, `fail`, `stop` | the part, the names of its runs, the words given; for `stop` also the time of the run file |
| `ask` | the ids of the open questions |
| `merged`, `merge` | the number of the pull request, and its head |
| `finished`, `heal` | the folder |
| `plan` | the tasks of all its plans |

**The agents of a part.** From the runs of `state.run_states(<runs folder>, part)`, in the repository where the command is typed. Runs of a close (`args.from` is `close`) are left out here.
- An agent is a task of the plan, or a repair: a unit that begins with `fix` or `resolve`, once for each run. A task or repair that was tried again is one agent, and its newest try counts.
- Its state, in this order: `done` (released, and its last line begins with `done`), `failed` (released otherwise), `stopped` (not released, and its run does not live, by `cleanup.running`), `asking` (the worker has `asking` set, and an entry of `relay` with its `dispatch` has neither `answer` nor `refused`; both, because the run clears `asking` of an agent that went on by itself and leaves the entry), else `working`. A task without a worker is `todo`, or `done` when the newest run has it in `args.done`.
- Its title: `title` of the task, else the heading `### T1: ...` of the plan, else the id. A repair is called "After the first checks" (`fix-*` in a run without `args.fix`), "After the first review" (in a run with it), "A conflict between two branches" (`resolve*`), counted on by first to tenth.
- Its sentence is `did` of its report, read with `report.recorded_file` and `report.read_report_json`: one line, cut at 160 letters. Anything else than a text is left out.
- Its time runs from `started` to the time of that report file. One that works or asks counts until now, one that was stopped until the time of the run file (`state.json`). One that failed without a report has no time. Its commits are in its last line (`commits=3`).
- Its price: `cost._folder_tokens` with the window of its run (above) and `cost.price`, over all its tries.

**Waves.** From the plan of the part. A wave is done when all its tasks are. The repairs stand together as the last column, "One repair" or "Four repairs". One repair has its own sentence, several have "What the checks and reviews found."
- The time of a wave is the time in which at least one of its agents worked, so two side by side do not count twice. The time of a part is the same over all of them.
- A price is left out when the transcript of one Claude agent in it cannot be read, or its model has no price. An agent of another program does not count and does not hide the sum. A time is left out in the same way.
- The name and sentence of a wave with one task are that task's. With several: the words of the lead, else the titles one after the other and no sentence.
- **The words of the lead,** given to the function as a table: `{"1": {"name": "The ground", "did": "A place for the new code, with checks of its own."}}`. For each finished wave with several tasks and without words, the function also gives one line back: `wave 1 needs a name and a sentence. Its tasks: <title>: <did> | <title>: <did>`.
- A wave at work says "At work now.", one to come "Still to come."
- With more than six columns, the first ones fold into one until six are left: "Waves 1 to 4", "Ten agents. A click shows them."

**The words of each card.** As drawn: `nums`, the goals and the findings have digits. In "two of four waves", "Ten agents", "Four repairs" and "two reviewers" numbers up to twelve are words. A part is its number ("07.2"), and a phase without subphases its name ("Checkout is built"). A name is `title` of the task that stands for the folder in the phase's plan, else the slug in words, with a capital.

| Card | `title` | `sub` | `nums`, then `price` | What it also holds |
|---|---|---|---|---|
| `waves` | "07.2, two of four waves done" | the name | agents that have begun, time | `waves` |
| `built` | "07.2 is built" | the name | agents, time | `waves` |
| `look` | "02.3 is ready to look at" | the name | agents, time | `strip` |
| `ask` | "07.2 has a question" | the title of the task that asked last, and ", the others go on" while another agent works | how long it asks (`ask_since`), no price | `strip` |
| `fail` | "07.3 needs you" | see below | since when (the time of the run file), no price | `strip` |
| `stop` | "The run stopped" | "Usage limit" when the lead said so (`limit`), else none | since when, no price | `strip` |

- `fail`: "The checks are still red after three repairs" when `result.why` begins with `mechanical limit exhausted` and the last `integrate` step of the run has no `conflict`; the number is that of the `fix` agents of the run. "Its repairs are used up" when it begins with `rounds exhausted`. Else no `sub`. No other text of a run goes on a card, and never a question.
- Times: "6m", "1h 52m", from 48 hours on "2d 4h", at least "1m". A time since something, under one minute, is left out. Money: "$14.74".

**The facts,** the contract between this file, the command and the drawing. A key without a value is not there.
```json
{"kind": "built", "mark": "waits", "title": "...", "sub": "...", "nums": ["7 agents", "51m"], "price": "$14.74",
 "waves": [{"label": "Wave 1", "name": "...", "said": "...", "time": "17m", "price": "$3.68", "opens": true, "fold": [3, 2, 4, 1],
            "agents": [{"role": "build", "state": "done", "title": "...", "did": "...", "time": "6m", "commits": "4 commits", "price": "$0.86"}]}],
 "strip": [[{"role": "build", "state": "done"}]],
 "parts": [{"n": "1", "name": "...", "line": "3 tasks", "strip": [[{"role": "build", "state": "todo"}]]}],
 "ticks": {"count": 16, "tone": "plain"}}
```
`mark` is `waits` (`plan`, `ask`, `look`, `merge`), `failed` (`fail`, `stop`), or not there. `role` is `build`, `review` or `fix`. `label` of the last column is "Repair". `opens` is true for a wave that is done, on `waves` and `built`. `fold` is only on a folded column: how many agents each of its waves had, and `agents` then holds all of them.

`strip` has one list for each wave, the last six at most, then one for all reviews, then one for all repairs. Each has at most five blocks, and an agent that asks or failed is always one of them. `tone` is `plain` or `good`, and `count` is at most 24.

**The samples.** `tests/card_samples.json` has the facts of all 16 states, by the id of the manifest, in the shape above, with invented names and invented numbers.

**The test** builds a toy part with `tests/helpers.py`, gives `CLAUDE_CONFIG_DIR` a folder of its own, and calls `card`. The time of now is given to it, and nothing waits. It is one table where it can be: a few lines of a run, and what a person reads.

Done when both tests pass, with `tests/test_cost.py`, `tests/test_wave_cost.py`, `tests/test_cost_orchestrator.py` and `tests/test_panel.py`.

### T2: the command and its page
`apex card KIND FOLDER [--words-file PATH|-] [--limit] [--pr N]`, one row in `routes.py`: `("card", None, "card", [], ...)`, and `card` in the list `PLANS` there, since it reads plans. `FOLDER` goes through `plan_step.resolve`. The command is typed in the worktree where the part is built, as `apex wave run` is: runs and pull requests are looked for from there.

| What happened | Exit | stdout | stderr |
|---|---|---|---|
| A card | 0 | only the line for Orca | the waves that need words, if any |
| Shown before, `Nothing`, no `ORCA_CHAT_SCRATCH_DIR`, or its folder cannot be written | 0 | nothing | one line |
| `NotTrue` | 1 | nothing | the reason |
| A wrong word or option, words that are not in their form | 2 | nothing | the usage or the reason |

- **The line for Orca,** with the bare name of the page and never a path, and the title without `"`: `::orca-visual{file="apex-07.2-built-3f9a1c20.html" title="07.2 is built"}`.
- **The name of the page:** `apex-<number or slug>-<kind>-<8 letters of the hash of about>.html`, under 512 KB, directly in the folder of the chat. When it is there, the card was shown.
- **The words of the lead:** `--words-file` with the JSON of T1, through `textopts.expand`.
- **Into the page.** `page(facts)` in `commands/card.py` gives the whole page as text, and `show(page, name, title)` does the rest ("One place knows the host"). `<`, `>` and `&` in the JSON are written as escapes, so a title can never end the script. `templates/card.html` is a plain page here that shows the facts as text. T4 draws it.
- **The samples as pages:** `python3 tests/test_card_page.py --pages <folder>` writes one for each sample, `<id>.html`, with a line that stands for the chat: `:root{--foreground:#f5f6f6}`, and for the two in light `#131414`. Without the option the file is a test like the others.
- **The texts.** `### apex card` in the guide: the kinds, where each number comes from, that a finished phase counts the lead's work, that a paused agent counts from its last start, the words of the lead, `did`, and the exits. Under `### apex wave`, one sentence: an agent's price counts only the time of its run. The website's list of commands gets the command too. No new row in `permissions.json`: a rule goes in only after a denial was seen.

Done when the test passes, with `tests/test_agent_guide.py`, `tests/test_entry.py` and `tests/test_harness_neutral.py`.

### T3: the cards of a plan, a pull request and an end
Five functions in `lib/apex/cards.py`, in the table and the shape of T1. Runs are read in the repository where the command is typed and in the one that holds the documents, each once.

| Card | `title` | `sub` | `nums`, then `price` | What it also holds |
|---|---|---|---|---|
| `plan` | "The plan is ready" | the name of the phase | "7 parts", "22 tasks" | `parts`, `line` "3 tasks", every agent `todo` |
| `merged` | "07.1 is merged" | "#140, read by two reviewers and Gemini" | "17 of 40 findings repaired" | |
| `merge` | "#140 waits for your merge" | the name | "16 checks passed" | `ticks`, `plain` |
| `finished` | "Factory is finished" | the goals | agents, time | `parts`, `line` "#140  $18.24" |
| `heal` | "The clean-up is finished" | "Heal 07" | "24 pieces", "23 repairs" | `ticks`, `good`, one for each piece |

- `plan`: the subphases and their plans. Without subphases only the tasks, and no `parts`.
- `merged` and `merge` need `--pr`, and read it with `pr.read`. `merged` is true only when GitHub says merged. `merge` only when `can_merge` of `panel._pr_view` is true: the gate writes "owner merges" on a critical pull request from its first minute, before anybody has read it. No `gh`, or no answer, is `NotTrue`.
- Who read: the seats of the first pass (`r1`, `r1-review`, `r1-sec`) that ended well, in the newest run of a close of that folder. The Claude ones are counted, a Google model (`record.family`) is "Gemini". Without such a run only the number stands there.
- Findings: `found` and `fixed` of `cost.findings_cost(...)["total"]`. With none found, or none repaired, the number is left out.
- `finished` is true only when the phase is closed (`state.last_stage`). Goals: "All 5 goals are met" or "4 of 5 goals are met" from the last `criteria` of a closing run whose `part_dir` is the phase's own folder, where only `yes` counts as met. Without one, "5 goals", from the plan.
- `finished`, each part: its last number, its agents with the reviews, its price, and the pull request out of the `closed` row of its `audit.tsv` (`PR <address>`), where there is one. A cancelled part is left out.
- `finished`, the phase: the time as in T1, over all parts. **The price has two sources:**
  - *The lead's chats* are those bound to the phase in Apex's folder of the repository that holds the phase's **documents**: `cost.orchestrator_cost(state.sessions_dir(<phase>), ...)`, their subagents included. Not those of the place where the command is typed, and not the chat that types it (`env_sid` stays empty): for the factory phase that gave $12.52 instead of $94.19, and nothing said so.
  - *The workers* come from the runs in **every** repository where the phase has some: the one of the documents and the one where the command is typed, each once, with `cost.workers_cost`.
- That price is left out when no chat is bound to the phase, when a bound chat or one Claude agent has no transcript, when a model in it has no price, or when a part has no run in either repository. In that last case agents and time of the phase are left out too, and the part shows its name alone.
- `heal`: a run belongs to it by its folder, or by its branch (`apex/<milestone>-heal-<number>-`), because some runs name a temporary folder. The number of the piece is always that of the last folder of `part_dir`. For the clean-up of Plasma this gives 24. Repairs are the pull requests in the line `Pull requests:` of `status.md` (02.2). Without the line, or without runs, the number is left out. `heal` is true only when `state.heal_open` says it is closed.

The test asks a stand-in for `gh`, as `tests/test_pr.py` does. Done when it passes, with `tests/test_pr.py` and `tests/test_wave_cost.py`.

### T4: the look, from `chat-cards.html`
- `templates/card.html` draws each of the 16 states of `../demo/settled/chat-cards.html` from the facts of T1. Style and drawing come from that page. Its data does not.
- **What to leave behind.** That page holds things it does not draw: the function `clock` with `hm` and `dd`, the logo `CL` and the class `.bd`, the classes `.ft`, `.fx` and `.say`, the font `ApxMono`, and most of the icons. Take only the icons in use: `build` and `fix` for the agents, and for the round mark `layers` (`waves`), `tick` (`built`), `ok` (`finished`), `merge` (`merged`, `merge`), `heal`, `plan`, `talk` (`ask`), `review` (`look`), `warn` (`fail`), `zap` (`stop`).
- **Text goes in with `textContent`,** never as markup: titles and sentences are written by agents. `innerHTML` is only for the icons, which are fixed.
- **Colours.** The names of the drawn page (`--c0`, `--fg`, `--build` and so on) are its own, on `.apx`. Never set `--card`, `--muted`, `--border`, `--background` or `--foreground`: Orca gives those to its theme.
- **Dark or light.** An element with no size (never `display: none` and never `hidden`, which send no event) has `color: var(--foreground, CanvasText)`, with `color-scheme: light dark` on it, and a transition of 1 ms on its colour. Its computed colour, put on a canvas of one pixel, says how light the text of the chat is (Orca may give a colour in any notation). Light text: the dark card. Dark text: the light card. Where nothing gives `--foreground` (a plain browser, another host), the setting of the system decides. The event `transitionrun` of that element tells of a change, however Orca makes it, and nothing asks again by the clock. With `--foreground` there, the setting of the system is never asked: in the trial it was light and the chat dark.
- **Open and closed.** On `waves` and `built` each column with `opens` is a button. A click opens its panel, a second click closes it, another column takes its place. The pressed column keeps the focus, and Enter and Space work. The panel's heading: the name, the label, the time, the price. Each agent: its tile, title, sentence, time, and under the time its commits and its price. A folded column opens on all its agents.
- **Limits.** More than four agents in a column show as three and "+13". Name and sentence are cut after two lines. Up to eight parts stand side by side, more stand in two rows with the same grid. Without a price or time the place closes.
- The page is as wide as the reply and as high as its content: no height of the window, no space at the sides, no background of its own around the card.
- The font Geist is inside the page as data, taken from the settled page. `NOTICE` names it with its licence (OFL-1.1). No request to the network.

**How to compare.** The committed samples have invented names. For the comparison, copy the texts of the settled page into facts in your scratch folder, make the pages with `page` of `commands/card.py`, and lay each beside `?frame=1#state=<id>` at 840, 1016 and 420 px. That file is never committed. Look at `built` and `ask` in light too, and change `--foreground` while a page is open: the card follows without a reload.

The owner reviews this task in the chat of the lead. That is why it is blocking.

### T5: when the orchestrator shows one, and the sentence of an agent
One sentence at each place, no new step.

| Text | When | Card |
|---|---|---|
| `executing.md` | a turn that comes anyway while the run goes on (a message of the run, a word of the owner), before the answer | `waves <part>` |
| `executing.md` | a question of a worker that goes to the owner | `ask <part>` |
| `executing.md`, `done` | `apex wave --run <R>` said that the gate passed | `built <part>` |
| `executing.md`, `failed` and `needs-owner` | the run ended, and the lead does not start it again in this turn | `fail <part>` |
| `executing.md`, a cut run | it stays cut at the end of this turn; `--limit` when Orca's message named a usage limit | `stop <part>` |
| `phase-review.md` | the question of the review, of a part with a `ui: true` task | `look <part>` |
| `closing.md`, e | `apex pr wait` ends with 3, or the arming says that the move is the owner's | `merge <folder> --pr <N>` |
| `closing.md`, e | `apex pr wait` ends with 0, and the pull request was of one part of a phase that goes on | `merged <part> --pr <N>` |
| `closing.md`, 5 | the phase is closed and its last pull request merged, or there is none | `finished <phase>` |
| `stop.md`, 1 | the first line of the message of the stop | `plan <phase>` |
| `skills/heal/SKILL.md`, 8 | the heal is closed and committed | `heal <heal folder>` |

- **The rule,** once in `executing.md`, and in one short sentence in `stop.md` and `skills/heal/SKILL.md`, which are read without it: run the command, put the line that the command prints alone on a line of your reply, and your own words under it. When it prints nothing, go on without a card. Never take a turn only for a card.
- **Where it is typed:** `executing.md` says it with the rule: from the part's worktree, never from the main checkout of another repository, where the part has no run. `plan` and `heal` are typed where the chat stands.
- One reply holds one card of a part. The one that needs the owner wins: `ask` over `waves`, `look` over `built`, `finished` over `merged`.
- **A pull request that the gate has not read yet:** for some seconds after the review record is posted, `apex card merge` ends with 1. `closing.md` says to ask for it again at the next turn that comes anyway.
- **The words for a wave,** in `executing.md`: when stderr names waves that need words, write for each a name of at most four words and one sentence of at most 90 letters, in plain words, from what it printed. Run the command again with `--words-file -`, and show only the last line it printed.
- **`agents/executor.md`, `## Report`:** the key `did`, in the list and in one sentence. For `done` only: what works now that did not before, one sentence in plain words, at most 90 letters, no name of a file, no code, because the owner reads it on a card. An example: "Two runs never write on one branch."
- `skills/heal/SKILL.md` is changed by the factory phase too, in its step 6 and the text about issues. Touch only step 8. Whoever merges second keeps both. `skills/execute/SKILL.md` and `playbooks/orchestrating.md` belong to it: leave them.
- The test finds every `apex card <kind>` in `skills/` and compares it with `KINDS`, both ways.

Done when the test passes, with `tests/test_harness_neutral.py`, `tests/test_agent_guide.py` and `tests/test_close_record.py`.

## Size
Normal, five tasks in three waves. T1 fixes the shape that the others rest on. T2 and T3 share no file, and neither do T4 and T5, so each pair runs side by side. The part has no owner step but the look.
The five tasks run one after the other, although T2 and T3, and T4 and T5, share no file: the page (02.3) and the factory phase build at the same time, and no more than three builders may run on this PC. The part is built on a branch of its own, `apex/v1-02-chat-cards`, from the head of 02.2, because the owner wants to see the cards soon.
