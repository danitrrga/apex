---
{
  "size": {"tag": "small", "parts": 1, "agents": 1},
  "criteria": [
    {"id": "C1", "text": "Each state of `decision-page.html` matches at each width of its manifest, pixel-level.", "measure": "The owner's review of each of the four states beside the page, at 1010 and 620 px, on a page built from a `decisions.json` with the same questions."},
    {"id": "C2", "text": "Every kind of question that exists today still works, and the answer an agent gets has not changed by one letter.", "measure": "On this PC, in the design plugin: `node --test verdict/verdict.test.mjs` exits 0; `node verdict/verdict.browser.test.mjs` exits 0 and prints how many checks ran, none failed; `node verdict/verdict.mutants.mjs` prints `0 not caught`. A line `NOT RUN, NOT ARMED`, or zero checks, fails this criterion. `git diff` shows no change in `verdict/page.cjs`, which makes the answer. The example in `verdict/example/`, with its eight kinds of items, is answered once by hand, and the copied JSON is the same as with the old page."},
    {"id": "C3", "text": "A page opened again after the change keeps the answers the owner had given.", "measure": "A page with half its answers given in the old version is built again with the new one and opened in the same browser: the answers are there."}
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 4,
      "type": "feature",
      "wave": 1,
      "files": ["verdict/client.js", "verdict/style.css", "verdict/verdict.mjs", "verdict/verdict.test.mjs", "verdict/verdict.browser.test.mjs", "verdict/verdict.mutants.mjs", "verdict/README.md", "scripts/test_verdict_page.py", "system/surfaces.md", "system/design-session/session-brief.md", "verdict/fonts/", "NOTICE.md"],
      "depends_on": [],
      "tests": [
        {"run": "node --test verdict/verdict.test.mjs", "measures": "that the built page carries everything it needs in one file, the fonts included, and that the same answers give the same JSON; green on today's code first", "red": "with the font named by its path: `the page asks for a file beside it: fonts/...woff2`"},
        {"run": "node verdict/verdict.browser.test.mjs", "measures": "that a person can pick, change, write a note, undo and copy, with the mouse and with the keyboard, that nothing moves by itself after a choice, and which picture stands under which option", "red": "with the next question opened after a choice: `question after Choose b = 2, want 1`; with the pictures given out by place only: `picture under option b = a.html, want b.html`"}
      ],
      "size": "big",
      "ui": true,
      "review": "blocking"
    }
  ],
  "not_built": [
    {"what": "The short text that the drawing copies (`1 a; 2 b`)", "why": "Agents read the JSON of today. The drawing's text was only a sample. What the owner sees, a button and `Copied`, is as drawn."},
    {"what": "Going to the next question by itself", "why": "The drawing does not do it, and a test of today forbids it: the page must not move under a person's hand."},
    {"what": "A field in `decisions.json` that ties a picture to an option", "why": "It would change `page.cjs` and every agent that writes such a file. The rule below reads what they write today."},
    {"what": "A server, or an answer that is sent by itself", "why": "The tool had one and it was taken out on purpose."}
  ],
  "later": [
    {"what": "A workflow in the design plugin that runs its tests", "why": "It has only the review gate today. It is a critical file of another repository and not part of a look. The lead files it as an issue there."}
  ]
}
---

## Goal
The page where the owner is asked to choose looks like the rest: the options as tabs over their picture, and a bar at the bottom that counts the answers and copies them.

## Approach
Read `## Rules for every task` in `../plan.md` first. The reference is `../demo/settled/decision-page.html`; how to read it is in `../02.3-new-page/plan.md`, "What to take from the settled page". This part carries out the line on the decision page in the assumptions of `context.md`.

**How it is built.** The design plugin is a repository of its own (its default branch is `main`), and it has no settings of Apex, so `apex wave run` cannot build there. The lead does it by hand, with the same roles:
1. A worktree through Orca, on the branch `feat/decision-page`. The checkout on this PC is the one Plasma uses live, so nobody writes in it.
2. `playwright-core` 1.66.1 in a scratch folder outside every repository, and its path in `VERDICT_PLAYWRIGHT`. This PC has none where the test looks, so today the browser test runs nothing here. The brief names the path.
3. `apex agent start executor --size big --brief <file> --worktree <it>`, started from Apex's checkout. The brief holds the task below, the three criteria and the path of the settled page.
4. A pull request. It is medium: one reviewer in a new session with another model than the builder's (`apex agent start reviewer`), its record with `apex tags record --check` and then `--post --pr <N>`, and `apex tags arm --pr <N>`. GitHub merges it.
5. The result goes into this folder: the record as `research/close-record.json` and the stage rows by command. So it never touches the record of a part of Apex.
6. The checkout on this PC takes the new `main`. From then on the page is live.

### T1: the page
**First the tests, on the old page.** Before anything is drawn new:
- The browser test finds Chrome or Edge on Windows too, in their usual folders. Today it looks at two paths of Linux only.
- When it cannot run, it says `NOT RUN, NOT ARMED` and ends with 77, and with 1 when it ran zero checks. Today both end with 0 and look green. `scripts/test_verdict_page.py`, which starts it, passes the 77 on, and its text says so.
- Run it once on the old page, and keep the number of checks.

**Then the page.**
- `page.cjs` is not changed. It decides what an answer is; only the drawing and the clicks change.
- One question at a time. The row of numbers in the bar goes between them. Nothing moves by itself: a click on "Choose b" marks b, and the page stays.
- **Which picture belongs to which option.** `figures` and `options` are two lists. A figure belongs to the option whose key its caption begins with (`b`, `b: bottom`, `b, the stack`; the key as a whole word). For the figures that name no key: when there are as many figures as options, the one at the same place. Any other figure stands above the tabs. An option without a figure shows its text alone. One function, and a small table in the browser test.
- Options with figures are tabs over their picture; options without one are the state `words`; a table is the state `rows`.
- The kinds that are not drawn (approve, danger, rank, number, pin, only to read) are built from the same parts: the panel, the row, the button. They lose nothing they can do.
- What stays: notes on a question and on a row, the note at the end, undo and redo, "Accept recommendations", the recommendation, answers kept in the browser under the same key, "changed since you answered", the reason that is owed, groups, search and marks of a table, light and dark, the keyboard.
- The page stays one file without network: the fonts go in as data. The plugin's own folder `fonts/` has no Geist, so the two files come out of the settled page (the two `@font-face` rules at the start of `#css12`) into `verdict/fonts/`, with the text of their licence (SIL Open Font License 1.1) beside them and a line in `NOTICE.md`.
- **The planted faults** (`verdict.mutants.mjs`) change exact lines of `client.js` and `style.css`, which the new page no longer has; one that finds no place counts as an error. Each is written again for the new code, with the same fault for a person. One whose behaviour is gone from the page is deleted, and the report names it. The checks of the browser test that click on the old structure are written again in the same way: what a person does stays, the way to the button changes.
- The README says what the owner sees and the rule for pictures. The format of `decisions.json` and of the answer does not change. `system/surfaces.md` and `system/design-session/session-brief.md` still say "options side by side": one line each.

Commit after each of these steps that is green.

Done when the three commands of the second criterion pass and the four states match.

## Size
Small, one task. It is big for its agent: one script and one style sheet draw the page, so two agents would write the same files.
