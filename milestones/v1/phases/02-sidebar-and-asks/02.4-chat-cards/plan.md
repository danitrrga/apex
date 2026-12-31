---
{
  "size": {"tag": "normal", "parts": 1, "agents": 2},
  "criteria": [
    {"id": "C1", "text": "Each state of `chat-cards.html` matches at each width of its manifest, pixel-level.", "measure": "The owner's review of each of the five cards beside the page, at 720 and 420 px, in the chat of the lead."},
    {"id": "C2", "text": "The five cards come at the turns the orchestrator takes anyway, with true numbers, and cost no extra turn.", "measure": "In the first real run after this part is live, the lead shows each card that happens and none makes a turn of its own. The numbers are those of `apex wave --run`, `apex wave cost` and `apex pr status`. A value nobody knows is left out, and goals that nobody has judged show only their number."},
    {"id": "C3", "text": "Outside a chat of Orca, in Codex, Antigravity or a plain terminal, everything goes on as before.", "measure": "`python3 tests/test_card.py` exits 0 with its case without `ORCA_CHAT_SCRATCH_DIR`: exit 0, nothing on stdout, one line on stderr, no file. `python3 tests/test_harness_neutral.py` exits 0."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 3,
      "type": "feature",
      "wave": 1,
      "files": ["lib/apex/commands/card.py", "lib/apex/routes.py", "templates/card.html", "tests/test_card.py", "docs/agent-guide.md", "apps/webpage/src/content/docs/apex/commands.md"],
      "depends_on": [],
      "tests": [
        {"run": "python3 tests/test_card.py", "measures": "the facts in each of the five cards of a toy phase, that a second card of the same part begins after the last wave shown, and what happens without a chat of Orca", "red": "with every wave shown each time: `waves in the second card = [1, 2, 3], want [3]`; with a missing price written as a number: `price of a Gemini agent = 0, want none`; with a title put into the page as it is: `a title with </script> ends the page's data`; with goals that nobody judged counted: `finished card = 0 of 5 goals met, want 5 goals`; for a phase without subphases: `title = 01-alpha is built, want Alpha is built`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T2",
      "part": 3,
      "type": "feature",
      "wave": 2,
      "files": ["templates/card.html", "NOTICE"],
      "depends_on": ["T1"],
      "tests": [],
      "size": "normal",
      "ui": true,
      "review": "blocking"
    },
    {
      "id": "T3",
      "part": 3,
      "type": "feature",
      "wave": 2,
      "files": ["skills/execute/references/executing.md", "skills/execute/references/phase-review.md", "skills/execute/references/closing.md", "tests/test_skill_descriptions.py"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "python3 tests/test_skill_descriptions.py", "measures": "that every kind of card a skill asks for is one that the command knows", "red": "with a kind that the command does not have: `executing.md asks for apex card done, the command knows built, asks, stopped, merge, finished`"}
      ],
      "size": "small",
      "ui": false
    }
  ],
  "not_built": [
    {"what": "A card for each wave right away", "why": "Each would cost a turn of the orchestrator. The owner chose one card with a row for each wave since the last."},
    {"what": "A card that changes after it was shown", "why": "Orca has no way for it. The sidebar is the place that moves."},
    {"what": "A card written by the orchestrator itself", "why": "A page of 40 KB written by a model at each turn costs more than the whole command and is wrong sooner or later."}
  ],
  "later": []
}
---

## Goal
In the chat of a run the owner sees what is built, what needs them and what is finished, in the look of the sidebar, and not as raw lines.

## Approach
Read `## Rules for every task` in `../plan.md` first. The reference is `../demo/settled/chat-cards.html`. This part carries out the decision "In the chat, finished waves show as one card".

**What makes the page of a card.** Apex is Python and needs no Node, so a new command does it: `apex card`. It reads the run files, puts the facts as JSON into `templates/card.html`, writes the page into the folder of the chat and prints the one line that shows it. The drawing is a small script inside the page. So a card costs the orchestrator one short command and one line of its reply.

Two shapes were weighed. The reader in TypeScript could give the facts, so that they are worked out once. But then a chat would need Node, which Apex does not ask for today. The command reads what it needs through the functions that `apex wave cost` and `apex wave list` already use. When Apex is TypeScript, the factory phase ports it and can use the reader.

**Which waves were already shown.** Kept in the name of the page in the chat's own folder (`apex-07.2-w1-3-<short id>.html`), so there is no new file of state. A new chat starts with all waves of the part, which is right for a chat that has shown none.

Before this part the lead has shown one card by hand in a real chat (`../research/trials.md`). If that failed, this part is not started and the owner hears it.

### T1: the command and its facts
- `apex card built --part <folder>`, `asks --part <folder> --unit <T1>`, `stopped --part <folder>`, `merge --part <folder> --pr <N>`, `finished --phase <folder>`.
- With `ORCA_CHAT_SCRATCH_DIR`: one page, a new name each time, under 512 KB, and on stdout only `::orca-visual{file="..." title="..."}`. Without it, or when the folder cannot be written: exit 0, nothing on stdout, one line on stderr. A run or part that is not there is exit 1 with its reason; a wrong word is exit 2.
- The facts, as one JSON object in the page: `kind`, `mark` (`done`, `waits`, `failed`), `title`, `sub`, `usd`, `seconds`, and by kind:

| Card | What it also holds |
|---|---|
| `built` | `rows`: for each wave its number, its agents with role and state, their titles, seconds, dollars |
| `asks` | `waves`: the small map, each agent with role and state. `seconds` is since when it asks |
| `stopped` | `waves`. `sub` is the reason where one is known in words ("Usage limit"), else it is left out. `seconds` is since when it stopped, not how long it ran |
| `merge` | `checks`: how many passed, of how many |
| `finished` | `parts`: for each subphase its number and **each agent** with role and state, in their order, because the card draws a tick for each. `sub` is "5 of 5 goals met" only when a closing review of the whole phase judged them, else "5 goals" |

  What is not known is left out.
- A phase without subphases uses its name where another has the number: "Checkout is built". So does a heal.
- The words are those of the drawing: "07.2 is built", "07.2 has a question", "The run stopped", "#140 waits for your merge", "Factory is finished". The question itself is not on the card: the orchestrator writes it under it.
- `<`, `>` and `&` in the JSON are written as escapes, so a title can never end the script.
- `templates/card.html` is a plain page here that shows the facts as text. The next task draws it.
- `routes.py`: a row for each kind, and `card` in the list `PLANS` there, since the command reads the plan of a part: an Apex whose documents still have their old name then refuses it with the sentence that all such commands use. The guide (`### apex card`) and the website's list of commands get it too. No new row in `permissions.json`: a rule goes in only after a denial was seen.

Done when the test passes, with `tests/test_agent_guide.py`, `tests/test_entry.py` and `tests/test_text_files.py`.

### T2: the look
- `card.html` reproduces the five states of `chat-cards.html`. Style and drawing come from that page; its data does not.
- The page is as wide as the reply and as high as its content. It follows the theme of the chat (`--foreground`, `--background`) and reads well in a plain browser.
- The Geist font is inside the page as data, taken from the settled page. `NOTICE` names it.
- No request to the network.

### T3: when the orchestrator shows one
One sentence at each place, no new step:
- `executing.md`: a question of a worker that goes to the owner (`asks`); a run that ended `done` (`built`); a run that ended `failed` or `needs-owner` (`stopped`).
- `phase-review.md`: the report of a part begins with `built`, when it was not shown yet.
- `closing.md`: a pull request whose move is the owner's (`merge`); the end of the close (`finished`).
- The rule, once: run the command, put its line alone on a line of the reply, and write your own words under it. When it prints nothing, go on without a card. Never a turn only for a card.

`skills/execute/SKILL.md`, `skills/heal/SKILL.md` and `playbooks/orchestrating.md` belong to the factory phase's 07.4: leave them.

## Size
Normal, three tasks. The look and the texts wait for the command, then run side by side.
