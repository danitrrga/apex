---
{
  "size": {
    "tag": "small",
    "parts": 1,
    "agents": 1
  },
  "criteria": [
    {
      "id": "C1",
      "text": "The rows that Orca shows above a card say in words what happened, without the numbers of a run or a worker.",
      "measure": "The lead sees one row of each kind that happens in the next real run, and the owner reads them without asking what they mean. The titles are those of the table in this plan."
    },
    {
      "id": "C2",
      "text": "An answer still finds its question, and the orchestrator still finds everything it needs in the text of the mail.",
      "measure": "`python3 tests/test_wave_run_steer.py`, `tests/test_wave_run_resume.py`, `tests/test_wave_run_ci.py` and `tests/test_close_loop.py` exit 0. In the first real run a question is answered with a reply and reaches its worker."
    }
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 3,
      "type": "feature",
      "wave": 1,
      "files": [
        "lib/apex/execute/run.py",
        "lib/apex/execute/close.py",
        "skills/execute/references/executing.md",
        "skills/execute/references/closing.md",
        "docs/agent-guide.md",
        "tests/test_wave_run_steer.py",
        "tests/test_wave_run_ci.py",
        "tests/test_wave_run_resume.py",
        "tests/test_close_loop.py",
        "tests/helpers.py"
      ],
      "depends_on": [],
      "tests": [
        {
          "run": "python3 tests/test_wave_run_steer.py",
          "measures": "the title of a question and of the end of a run as a person reads it, that the text names run, unit and dispatch, and that a reply reaches the worker that asked",
          "red": "on today's code: `title of the question = [p T1 dispatch:ctx_1] which colour? blue or red, want p asks: which colour? blue or red`; with the unit only in the title and gone from it: `the mail names no unit`; with the question still cut out of the title: `the run stopped with \": which colour?\", want \"which colour? blue or red\"`"
        }
      ],
      "size": "normal",
      "ui": false,
      "review": "blocking"
    }
  ],
  "security_review": false,
  "not_built": [
    {
      "what": "Fewer mails, or none",
      "why": "The mail is what wakes the chat. Orca's row cannot be taken away by Apex."
    }
  ],
  "later": []
}
---

## Goal
Above each card Orca shows a row of its own for the mail of a run. Today it reads `[07.2-issue-to-pull-request T1 dispatch:ctx_890c3a84] ...`. After this it is a sentence.

## Approach
Read `## Rules for every task` in `../plan.md` first. This part carries out the decision "Orca's own message rows stay above the cards [...] and they get a title a person can read".

**It goes in now,** before the pull request of the factory phase. Its branch changes a few lines of `run.py` and `close.py` too and takes master in when this is merged; its chat knows.

**It is needed.** Orca's own code (read on 31 December in the installed version) makes the row of a mail from its title and then its text, in that order. So the title is what is read first, and the text begins with something new: never the title once more.

### T1: the titles
`<nr>` is the number at the start of the part's folder (`07.2`, `33`). For a phase without subphases, and for a close that is given the whole phase, it is the name of the phase in words ("Alpha" for `01-alpha`), as on the cards, since a bare `01` says nothing. One small function in `run.py`, which `close.py` calls too.

| What | Title | Must be in the text |
|---|---|---|
| a worker asks | `<nr> asks: <the question, 100 letters>` | part, unit, dispatch, run (is there today) |
| Orca reports an error of a worker | `<nr>: <Orca's own words, 100 letters>` | part, unit, dispatch (**new in the text**) |
| an answer cannot be passed on | `<nr>: the answer cannot be passed on` | which worker (is there) |
| Orca refused an answer | `<nr>: the answer did not arrive` | which worker (is there) |
| a worker is quiet | `<nr>: no sign of life for 15 min` | run, unit, dispatch and the two commands (is there) |
| the checks of a wave stay red | `<nr>: the checks of wave 2 are still red` | unit and jobs (is there; the unit is **new**) |
| the end of a run | `<nr> is built`, `<nr> failed`, `<nr> needs you` | run and why (is there) |
| the end of a close | `<nr> is reviewed`, `the review of <nr> failed`, `the review of <nr> needs you` | the whole last line (is there) |

- An answer finds its question by the thread of the mail, which is the id Orca gives. No code reads a title. Show that with a search before the change, and leave the thread as it is.
- One line in `run.py` takes the question back **out of the title** by counting letters (`subject[len(who) + 3:]`, in `steer`, where the orchestrator cannot be reached). With the new titles it would cut in the wrong place. It takes the text of the question itself.
- The texts that show or describe a title: the module text of `run.py`, `executing.md` (the first paragraph and the form of a question), `closing.md` (step 3 of "On GitHub") and the guide under `apex wave`.
- The four test files compare titles, two of them whole. Change what they expect, not what they look at.

- With it goes danitrrga/apex issue 142: `clean_env` in `tests/helpers.py` takes `ORCA_AGENT_SESSION_ID` out too, beside the other variables of a session, so that a test started from a chat of Orca behaves as on GitHub. `tests/test_stages.py` sets it itself where it needs it. A commit of its own.

Done when the four test files pass, with `tests/test_wave_run_faults.py` and `tests/test_harness_neutral.py`.

**An owner step follows this part:** the second moment to go live. That is why this task has a blocking review.

## Size
Small, one task. It has nine files because the same words stand in code, texts and tests.
