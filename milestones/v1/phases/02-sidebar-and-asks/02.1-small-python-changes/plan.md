---
{
  "size": {"tag": "small", "parts": 1, "agents": 2},
  "criteria": [
    {"id": "C1", "text": "One table of prices, in a data file that Python and TypeScript can both read, and every price Apex prints today stays the same.", "measure": "`python3 tests/test_cost.py`, `tests/test_cost_workers.py`, `tests/test_cost_orchestrator.py` and `tests/test_wave_cost.py` exit 0 with their expected amounts unchanged. `git grep -n 'PRICE = {' lib` finds nothing."},
    {"id": "C2", "text": "A plan can give each task a title that a person can read, and a plan without titles is as valid as before.", "measure": "`python3 tests/test_plan.py` exits 0. `apex plan lint` accepts the plans of this phase, which have no titles, with the same output as before."},
    {"id": "C3", "text": "Apex knows which chat leads a phase, also before its first run, and a chat outside Orca notices nothing.", "measure": "`python3 tests/test_stages.py` exits 0. After `apex stage` in a chat of Orca, `leads/` in Apex's folder **of the repository that holds the phase's documents** holds one file for the phase, also when the command was typed in another repository. Without Orca's variable there is none, and the output is the same."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 1,
      "type": "refactor",
      "wave": 1,
      "files": ["data/prices.json", "lib/apex/execute/cost.py", "tests/test_cost.py"],
      "depends_on": [],
      "tests": [
        {"run": "python3 tests/test_cost.py", "measures": "the dollars of one transcript with every kind of token, and a model that has no price; it is green on today's code first", "red": "with the price of a one-hour cache write left out of the file and taken as 1.25: `fixture $: got 16.2, want 19.2`"}
      ],
      "size": "small",
      "ui": false
    },
    {
      "id": "T2",
      "part": 1,
      "type": "feature",
      "wave": 2,
      "files": ["lib/apex/plan.py", "templates/phase/plan.md", "agents/planner.md", "docs/agent-guide.md", "tests/test_plan.py"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "python3 tests/test_plan.py", "measures": "that a task with a title is accepted, one without is accepted too, and an empty one is refused by name", "red": "on today's code: `tasks[T1].title: unknown field`"}
      ],
      "size": "small",
      "ui": false
    },
    {
      "id": "T3",
      "part": 1,
      "type": "feature",
      "wave": 3,
      "files": ["lib/apex/commands/stage.py", "docs/agent-guide.md", "tests/test_stages.py"],
      "depends_on": ["T2"],
      "tests": [
        {"run": "python3 tests/test_stages.py", "measures": "which chat is noted after a stage change of a phase and of its part, also typed in the checkout of another repository, that a refused change notes nobody, and that without Orca's variable nothing is written", "red": "on today's code: `the chat that leads 01-alpha = none, want orca-1`; with Apex's folder asked for without the phase's folder: `the note is in other/.git/apex, want toy/.git/apex`; with the note written before the table is asked: `the chat after a refused change = orca-2, want orca-1`"}
      ],
      "size": "small",
      "ui": false,
      "review": "blocking"
    }
  ],
  "not_built": [
    {"what": "The title in the state of a run, in a brief or in a message", "why": "Only the sidebar's reader uses it, and it reads the plan file. A second reader would bring it."},
    {"what": "A note of the chat from `apex phase new` and `apex session`", "why": "Wayfinder makes phases that it does not lead, and a chat can be bound to a phase only to look at it. Both would name the wrong chat."},
    {"what": "Cleaning up the notes of closed phases", "why": "One file of about 200 bytes for each phase. The reader shows a closed phase as finished whatever the note says."}
  ],
  "later": []
}
---

## Goal
The new sidebar needs three facts that nobody writes down today: the prices in a form TypeScript can read, a readable title for each task, and which chat leads a phase. They go in first, as one small pull request, so that the factory phase gets them with its next run.

## Approach
Read `## Rules for every task` in `../plan.md` first. This part carries out the line "Three small changes in Python" of the assumptions in `context.md`.

The pull request changes `lib/apex/execute/cost.py` and `lib/apex/plan.py`, so it is high: two reviewers, then GitHub merges it by itself.

### T1: the price table as a data file
- `data/prices.json`: `{"schema": 1, "per": 1000000, "read": "November 2026", "models": {"opus": {"input": 4.0, "output": 20.0, "cache_read": 0.20}, ...}, "write_5m": 1.25, "write_1h": 2.0}`. The four families and the numbers are those of `PRICE`, `WRITE_5M` and `WRITE_1H` in `cost.py`, in the same order: the first family whose name is in the model's name counts.
- `cost.py` reads it once, when it is loaded, and takes the three constants from it. No shared function for files of `data/` exists: `core/stages.py`, `core/tags.py` and `execute/brief.py` each build the path from their own place. Do the same here and add no helper. No caller changes.
- Green first on today's code, then the move.

### T2: a title for each task
- `title` is a new optional key of a task: a text that is not empty. Only the list of keys and one check in `_tasks` of `plan.py` change.
- The template gets it in its example, after `id`. `agents/planner.md` gets one sentence under `## Tasks`: what the task gives, in at most six words a person can read, not the name of a file.
- The guide says, where it describes the plan: what the key is, that only the sidebar reads it, and that an Apex from before this change refuses a plan with it. So a plan gets titles only when everybody who checks it has this version.
- Without a title the reader takes the heading `### T1: ...` of the plan, and then the id.

Done when the test passes, with `tests/test_plan_form.py`, `tests/test_plan_cli.py` and `tests/test_harness_neutral.py`.

### T3: which chat leads
- After a stage change that was taken, `apex stage` writes `<Apex's folder>/leads/<key>.json`. Apex's folder is `config.apex_dir(<the phase's folder>)`, always with that folder: without it the answer follows the place where the command is typed. The part 02.6 of this phase is run from a checkout of Plasma while its documents lie in Apex, and its note would land in Plasma. The folder must not be `sessions/`, because `cost.py` and `cancel_phase` read every file there.
- `phase` is the path of the **phase** from `.apex/` on, with `/`: `milestones/v1/phases/02-sidebar-and-asks`, and for a subproject `subprojects/shop/milestones/v1/phases/01-alpha`. For a part it is the phase that owns it. The key is the same path with every `/` as `--`.
- The shape: `{"schema": 1, "phase": "milestones/v1/phases/02-sidebar-and-asks", "orca": "<ORCA_AGENT_SESSION_ID>", "claude": "<CLAUDE_CODE_SESSION_ID>" or null, "at": <whole seconds, UTC>}`. One file for a phase; the newest chat replaces the one before, written beside and renamed.
- Without `ORCA_AGENT_SESSION_ID` nothing is written and an older note stays. A note that cannot be written never fails the stage: one line on stderr, the same exit code.
- `apex stage` prints what it prints today.
- The guide, under `### apex stage`: the file, its shape, who writes it, and who reads it (the sidebar's reader, `orca/src/reader/`). The factory phase moves this command to TypeScript later and needs these words.

Done when the test passes, with `tests/test_state_cli.py`, `tests/test_apex_dir.py` and `tests/test_agent_guide.py`.

**An owner step follows this part:** the approval in Orca (`../plan.md`, "For the owner"). That is why this task has a blocking review. The lead shows the list of rights that Orca prints. They are the same as today's.

## Size
Small, three tasks. The guide is written by two of them, so they are in two waves. T2 needs nothing from T1: it waits for it only because the factory phase has two builders at work and no more than three may run on this PC at once.
