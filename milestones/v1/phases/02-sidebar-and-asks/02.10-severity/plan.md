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
      "text": "\"Before the merge\" says how severe the pull request shown is and which tags decided it, as the owner chose it in drawing A, and opened it says whose move it is and what those tags mean.",
      "measure": "The lead lays the built page beside the drawings in `research/` at 360 px, in dark and in light: an open critical one, a merged high one, one with three deciding tags. Then once in the real panel on a merged phase."
    },
    {
      "id": "C2",
      "text": "What it says is what the review gate said. Where the gate said nothing there is no line, and no gap.",
      "measure": "`npm test` in `orca-ui` exits 0 with the cases below. For the merged pull requests of the phase `02-sidebar-and-asks` the picture of `node orca/src/reader/main.ts` has the severity that `gh` gives for each."
    },
    {
      "id": "C3",
      "text": "The page does not wait for it: a merged pull request is asked for once, and an open one costs no new question.",
      "measure": "`main.ts --time` prints one new question for each phase shown, and the second reading takes under 1.0 s."
    }
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 3,
      "type": "feature",
      "wave": 1,
      "files": [
        "orca/src/reader/",
        "orca-ui/src/Merge.tsx",
        "orca-ui/src/merge.css",
        "orca-ui/src/Page.tsx",
        "orca-ui/src/words.ts",
        "orca-ui/src/words.test.ts",
        "orca-ui/src/room.ts",
        "orca-ui/src/room.test.ts",
        "orca-ui/preview/cases.json",
        "orca-ui/preview/preview.tsx",
        "orca/panel/",
        "docs/agent-guide.md"
      ],
      "depends_on": [],
      "tests": [
        {
          "run": "node orca-ui/test.mjs pulls",
          "measures": "the severity, the deciding tags and the others of a pull request, from the gate's line and the repository's list of tags",
          "red": "on today's code: `#7 is severity undefined, want critical, decided by gate and keystone, also docs`"
        },
        {
          "run": "node orca-ui/test.mjs words",
          "measures": "whose move it is, in the words a person reads, for an open and a merged one",
          "red": "with the owner's move taken from the severity alone: `a medium one that waits for a look = It merges by itself, want Then you merge it`"
        },
        {
          "run": "node orca-ui/test.mjs room",
          "measures": "how many tags fit beside the pill at 360 px",
          "red": "with all of them drawn: `gate, hooks, protected = 3 shown, want 2 and +1`"
        }
      ],
      "size": "normal",
      "ui": true,
      "review": "blocking"
    }
  ],
  "security_review": false,
  "not_built": [
    {
      "what": "The severity in the rows of finished phases",
      "why": "14 of the 20 phases and heals with a pull request would say critical, so it tells nothing and is the loudest thing in the list. The owner saw it drawn and chose A."
    },
    {
      "what": "A colour for a level",
      "why": "Amber means only that something waits for the owner, red only that something failed. The levels differ by how filled the pill is."
    }
  ],
  "later": [
    {
      "what": "The expected severity, before there is a pull request",
      "why": "It follows from the files that the plan names and the repository's list of tags. It waits for 07.8 of the factory phase, which brings those rules to TypeScript; until then they would stand in two places. Measured on 31 finished pieces of work with the first version of each plan: 30 gave the severity that the pull request got. Drawn with a dashed edge and no fill."
    },
    {
      "what": "The same dashed pill in the list, on the subphases that are not done",
      "why": "There it tells which ones will need the owner. It needs the expected severity. Finished rows get none."
    }
  ]
}
---

## Goal
The owner sees why a pull request is theirs: how severe it is, and which tags made it so. Today the page says "yours to merge" and no reason.

## Approach
Read `## Rules for every task` in `../plan.md` first. This part carries out the decision "The severity of a pull request is a tag" in `../context.md`. The drawings are in `research/` of this folder (`A-*`, `A-open-*`, `A-three-*`, `A-long-*`, `B-long-open-*` for three tags opened, `four-*` for the levels). They were made on the real page, so the sizes below are right.

### T1
**Where it comes from.** The gate writes `<severity> [<tags>]: <what>` on the head of each pull request. `pulls.ts` reads that line of an open one already, for whose move it is.

- **Shape.** `Pr` gets one optional field, so `SCHEMA` stays: `severity?: { level: 'low' | 'medium' | 'high' | 'critical'; why: Tag[]; also: Tag[]; held: boolean; reviewed: boolean } | null`, and `Tag = { name: string; text: string | null }`. `held` and `reviewed` are the values that `openPr` works out today, so nothing is judged twice.
- **Open ones** need no new question.
- **Merged ones.** For each item shown, one request to GitHub for the line of the gate at the head of its merged pull requests, like `named` (one alias for each, the names as string literals). Its key holds their addresses, so a new one asks again and an answered one is never asked a second time. One measured request for seven took 1.5 s; it is never waited for. An answer without a gate's line is an answer too: no severity. A failed request leaves the field away, and the rest of the picture is as it is.
- **Which tags decided.** Those whose floor in `.github/tags.json` of that repository's main checkout is the level; the others go to `also`. Read with `kept`. The four that Apex sets itself (`BUILTIN` in `lib/apex/core/tags.py`) have their floor without the file. When none has that floor (a label raised it, or a path matched no tag), `why` is empty.
- **Names and texts.** `area:agent-config` is "agent config". The text is the description up to its first colon, comma, semicolon or bracket. `protected` has no description in the files: "files that every project protects"; `ui` is "what a person sees". A tag without a text shows its name alone. A `phase:` tag is left out.
- **A list that was cut.** An old gate cut the line at 140 letters and the one of today writes `...` in place of the last tags. Names that are whole are taken, `...` is dropped. The severity is always there.

**How it looks.** In `Merge.tsx`, one row between the last of Goals, Checks, Findings, Commits and the pull requests. It is about the pull request that Checks is about (`shown`); without a severity there is no row.

- The row is that of Goals: a button with `aria-expanded`, the label "Severity", the deciding tags in the middle, at the right the pill and the small arrow. `severity: boolean` beside `goals` in `Open`, closed at first.
- **The pill** is the one at the top of the page (`.pl1`), smaller: 11.5 px on 17, padding 1 px 9 px, radius 99 px, weight 500. Low has only an edge, `--fg` at 20% in `--card`, and its word in `--mfg`. Medium is filled with `--fg` at 15%, high at 36% (30% in light), both with the word in `--fg`. Critical is filled at 88% with the word in `--card`.
- **A tag** is the small button of another phase (`.also button`), smaller: 11.5 px on 17, padding 0 6 px, radius 7 px, an edge of `--border`, its word in `--mfg`. 4 px between two.
- **What does not fit** becomes one more tag, `+1` or `+2`. How many fit is a small function in `room.ts` that works with the number of letters, as `Waves.tsx` does for the names of the stages: two short ones and `+1` at 360 px, one of the longest and `+2`. For a reader of the screen the button's name holds all of them.
- **Opened:** one sentence, then each deciding tag with its text, the tags in one column as wide as the widest and their words in `--fg`, then "also" with the others in `--dim`, which may wrap.
- **The sentence** comes from `words.ts`. The number of reviews is none for low, one for medium, two for high and critical.

| The pull request | Sentence |
|---|---|
| open, reviewed, held | The reviews are done. **You merge it.** |
| open, not reviewed, held | It needs two reviews. **Then you merge it.** |
| open, reviewed, not held | The reviews are done. It merges by itself. |
| open, not reviewed, not held | It needs two reviews. Then it merges by itself. |
| open, low, not held | It needs no review. It merges by itself. |
| merged, reviewed | Merged, after two reviews. |
| merged, else | Merged. |

With one review: "The review is done" and "It needs one review". A low one that is held: "It needs no review. **You merge it.**"

- The sample data of the preview gets a severity on an open and on a merged pull request, with invented names, one of them with three deciding tags. `?look=all` prints no fault at 280, 340 and 520 px.
- `docs/agent-guide.md`: one sentence at the sidebar.
- The tests are cases in the files that are there. No new test file, and no test of a colour.
- The bundle is built last, in a commit of its own (`npm run build` in `orca-ui`).

Done when `npm run types`, `npm run check` and `npm test` in `orca-ui` and `orca plugin test orca` pass.

**The lead's own work.** The comparison of C1. A merged critical one is looked at once in the real panel: if the bright pill is too loud there, the owner sees a quieter form as a picture first. The `later` of this file is the place where the next plan finds the expected severity, with an issue that waits for 07.8.
