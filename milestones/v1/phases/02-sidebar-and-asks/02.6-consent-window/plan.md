---
{
  "size": {"tag": "small", "parts": 1, "agents": 1},
  "criteria": [
    {"id": "C1", "text": "The state of `consent-window.html` matches at the width of its manifest, as far as a terminal can: the same words in the same order and places.", "measure": "The test prints the window for the request of the drawing and compares it line by line. The owner looks at the real window on their Linux PC when they next use it; that does not hold the phase open."},
    {"id": "C2", "text": "Only a deliberate yes runs the command. Everything else is a no: Enter at once, any letter, Escape, a closed window, no terminal, and nobody there.", "measure": "`python3 tests/test_consent_adapter.py` exits 0 on Linux in the checks of the pull request, with the table of keys. On Windows it says `NOT RUN, NOT ARMED` and ends with 77, which is no proof."},
    {"id": "C3", "text": "The hook that opens the window, its rules, its time limit and its answers are as before, and nobody has to install or set anything.", "measure": "`python3 hooks/test_consent_guard.py`, `python3 tests/test_consent.py` and `python3 tests/test_consent_doctor.py` exit 0 on Linux. `git diff` shows no change under `hooks/`. `python3 scripts/dev/posix_calls.py --all` says `0 problem line(s)`, and `git grep -nw gum` finds nothing but the history of a test."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 5,
      "type": "feature",
      "wave": 1,
      "files": ["scripts/consent/omarchy", "tests/test_consent_adapter.py", "plasma/cli.py", "tests/test_consent_doctor.py", "docs/agent-guide.md", "README.md", "apps/webpage/src/content/docs/plasma/stack-settings.md", "apps/webpage/src/content/docs/plasma/health-checks.md"],
      "depends_on": [],
      "tests": [
        {"run": "python3 tests/test_consent_adapter.py", "measures": "a table of keys typed into a real terminal of the system, each with the answer it gives", "red": "with the letter y taken as a yes: `y = yes, want no`; with the marked word not looked at: `Enter at once = yes, want no`; with the time limit read as an answer: `nobody there = no, want timeout`"}
      ],
      "size": "normal",
      "ui": false
    },
    {
      "id": "T2",
      "part": 5,
      "type": "feature",
      "wave": 2,
      "files": ["scripts/consent/omarchy", "tests/test_consent_adapter.py"],
      "depends_on": ["T1"],
      "tests": [
        {"run": "python3 tests/test_consent_adapter.py", "measures": "that what is asked, the command, what changes, the risks and the folder are all on the screen, and that nothing in them can repaint it", "red": "with the changes left out as in the drawing's sample: `lines with abc123 = 0, want 1`; with an empty one shown: `a line Changes with nothing beside it`; with the command printed as it came: `an escape sequence reached the screen`"}
      ],
      "size": "small",
      "ui": true,
      "review": "blocking"
    }
  ],
  "security_review": true,
  "not_built": [
    {"what": "A window for Windows or macOS", "why": "Not part of this phase, by the assumptions of `context.md`."},
    {"what": "How long an undo takes", "why": "Nobody can know it."},
    {"what": "Keeping `gum confirm` for the two buttons", "why": "It always draws the yes first, and it takes the letter y as a yes at once. The approved drawing has the no first. Turning its two words round would make its exit code for a no mean yes, which is not acceptable in this window."}
  ],
  "later": []
}
---

## Goal
When a command wants to touch something that is live, the owner reads what it is in a calm order and says no or yes. No stays the answer when nobody is there.

## Approach
Read `## Rules for every task` in `../plan.md` first. File names here are paths of Plasma's repository. The reference is `../demo/settled/consent-window.html`. This part carries out the line on the consent window in the assumptions of `context.md`.

**How it is built.** Plasma is another repository with settings of its own. The lead makes a worktree of Plasma on the branch `apex/v1-02-consent-window` and starts `apex wave run --part-dir <this folder>` **there**, as the factory phase does the other way round today. The wave runs Plasma's checks on GitHub, so the test for Linux really runs. The close is `apex wave close --phase <this folder> --pr <N>` from the same worktree: its record lies in this folder and holds no file of another repository (danitrrga/apex issue 134). On this Windows PC a worker runs the test in WSL.

The path is critical in Plasma (`scripts/consent/`): two reviewers with different models, one of them for security, and then the owner merges.

### T1: the answer
- A small function in the adapter, in place of `gum confirm` (which `hooks/` does not know about): it puts the terminal into the mode for single keys, reads until the time is over, and always gives the terminal back as it was. About 30 lines, only the standard library.
- `termios` exists on Linux only, and `tests/test_stack_name.py` loads the adapter on Windows too. So it is imported inside a function, never at the top. `scripts/dev/posix_baseline.txt` allows this file **one** such import, and the hook before a commit refuses a second: `drain_input` and the new function take it from one small function that both call. The baseline file stays as it is.
- Two shapes were weighed: the two buttons of `gum`, or keys read by the adapter itself. The second, for the reasons in `not_built`.
- The table of keys, which is also the test:

| Keys | Answer |
|---|---|
| Enter at once | no |
| right, or Tab, then Enter | yes |
| right, left, then Enter | no |
| y, or any other letter, then Enter | no |
| Escape, Ctrl-C, or the input ends | no |
| nothing until the time is over | timeout |
| no terminal | no |

- What was typed before the question is thrown away first, as today (`DRAIN_S`, 1.5 s). The test would lose its keys to that. It loads the adapter as a module, sets the time to 0 there and calls the function that shows the window. No setting and no variable of the environment can change it, or a person could switch the protection off. The adapter's exit codes 0, 1, 3 and 4 and the file with the answer stay as they are.
- `gum` is needed for nothing else, so its check goes from the adapter, from the doctor row `consent` in `plasma/cli.py`, from the guide and the README, and from the two pages of the website that tell people to install it. A machine that has it notices nothing.
- The controls that the test's text lists for `gum` are replaced by those above, each seen red.

### T2: the order on the screen
- In this order: what is asked in bold, the project, the command on its own ground, then the two columns of the drawing (a grey word, and its lines beside it), the two words with the no marked, and the last line "The answer is no after 120 s.", with the real number.
- The drawing has only `Risks` in the two columns. Two facts that the window knows today and the drawing's sample did not have stand there too, under the command and in this order: `Changes`, `Risks`, `Folder` (where it was asked). One that is empty is not there, its word included. So a request without changes and without a folder looks exactly as drawn.
- A command with several lines keeps them all.
- Every text goes through `safe()`, as today. The colours are those of the terminal: bold, dim and reversed, no fixed ones.
- The title of the window is "plasma asks", where the terminal takes one.

**An owner step follows this part:** the merge. After it, `plasma update` on the Linux PC brings the window there.

## Size
Small, two tasks in one file, one after the other: first what an answer is, then how it looks.
