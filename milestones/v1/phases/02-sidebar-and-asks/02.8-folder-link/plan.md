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
      "text": "In a folder that names two projects the sidebar shows the approved page with the phases and heals of both; in a folder that names none it is as before.",
      "measure": "`orca plugin test orca` exits 0 with the case below. In the real Orca the lead looks at a bot's folder and at the main checkouts of both projects, at 340 px, beside the approved page: nothing new is on the screen."
    },
    {
      "id": "C3",
      "text": "With nothing at work the sidebar shows the phase or heal that was at work last, with its list, and not an empty page.",
      "measure": "The case of `read.test.ts` for the view at rest, with a second project. The lead looks at a bot's folder while no run is open."
    },
    {
      "id": "C2",
      "text": "A file cannot lead the sidebar to a place the owner has not opened in Orca.",
      "measure": "The same test: a path that is no project of Orca is passed over, and no program is started there."
    },
    {
      "id": "C4",
      "text": "The subphase that is open at first is the one worked on last, not the first that is not closed.",
      "measure": "The case below, and the factory phase in the real Orca: 07.3 is open, not 07.1."
    }
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 3,
      "type": "feature",
      "wave": 1,
      "files": [
        "orca/src/worker.ts",
        "orca/src/worker.test.ts",
        "orca/src/reader/inside.ts",
        "orca/src/reader/read.test.ts",
        "docs/agent-guide.md",
        "orca-ui/src/part.ts",
        "orca-ui/src/words.test.ts",
        "orca/panel/"
      ],
      "depends_on": [],
      "tests": [
        {
          "run": "orca plugin test orca",
          "measures": "which projects the reading is asked for, from a folder without documents that names two",
          "red": "on today's code: `the picture in a folder that names shop and till: none, want projects shop, till`; with the list of Orca not asked: `projects read = shop, till, elsewhere, want shop, till`"
        },
        {
          "run": "node orca-ui/test.mjs words",
          "measures": "which subphase is open when the lead is at none, nothing failed and nobody works",
          "red": "on today's code: `three parts built, none closed: open = 07.1, want 07.3`"
        }
      ],
      "size": "normal",
      "ui": false,
      "review": "blocking"
    }
  ],
  "security_review": true,
  "not_built": [
    {
      "what": "A view of all projects, or a switch between them",
      "why": "The owner wants the sidebar of the project and nothing else (`context.md`)."
    },
    {
      "what": "The commands of Apex in such a folder",
      "why": "`apex` needs a git repository. Only the sidebar reads the key."
    },
    {
      "what": "A key for the worktrees of a project",
      "why": "The reader finds the main checkout of a worktree and reads the key there."
    }
  ],
  "later": []
}
---

## Goal
The owner sees the Apex sidebar of a project also from a folder that is not that project, such as the folder of a bot, and Plasma with Apex counts as one project.

## Approach
Read `## Rules for every task` in `../plan.md` first. This part carries out the decision "The sidebar is the same wherever the owner is" in `context.md`. Plasma writes the key by itself in 02.9; this part reads it, so without Plasma one line written by hand is enough.

**The key.** `.claude/apex.json` of a folder may hold `"shows": ["<absolute path of a main checkout>", ...]` at the top. The reader already takes several projects (`homes`); today the worker gives it one.

### T1
- One small function in `reader/inside.ts` beside `homesOf`, which reads the same file: the folders that `shows` names. A file that is missing, half written or of another shape names none, as there.
- In `readOnce` of `worker.ts`, the homes are the folder's own project first, then those that `shows` of the same folder names, in that order, each once. For a worktree that folder is the main checkout. The file of a shown project is not asked again: a link is not followed twice.
- **A named folder counts only when it is a local git project in the list Orca gives** (`project.list`, `kind` git and `hostId` local, as `roots` today). That one rule keeps out an address of another computer and a place the owner never opened, since a repository of somebody else can carry this file. Today `readOnce` calls `homesOf` before it reads the list; the list comes first now, because `homesOf` already touches the disk. A name is compared with `same` against the path Orca gives and against the real path of that one (Plasma writes real paths). Only Orca's path is resolved and handed on, never the text of the file.
- With nothing at work the reader gives the item that was at work last as the view. 02.3 brought that; here it only has to hold for two projects together, whichever of them it was.
- No project left: the page says what it says today.
- What stands on top is as it is: the item of the branch in view, else the only one at work, else what the page takes.
- One case in `worker.test.ts`, seen red both ways named above, and one more project in the case of `read.test.ts` for the view at rest. No new test file.
- `docs/agent-guide.md`: the key in section 3 with the other keys of the file, and one sentence at the sidebar.
- Two projects can both have a `v2`. Their cards are told apart by the names of the milestones, which both have here; nothing is added to the card.

- **The open subphase, seen wrong in the real Orca.** `openPart` in `orca-ui/src/part.ts` falls back to the first part that is not `done`. A part whose agents are all done stays `active` until it is closed, so with 07.1 to 07.3 built it opened 07.1 while the work was in 07.3. Before that fallback comes the part, among those not `done`, in which an agent began last (`started`, else `ended`). The order before it stays, and with nobody having begun it is the first that is not done, as today. The comment of the function says the new order. One case beside the tests of words, seen red.
- The bundle is built last, in a commit of its own (`npm run build` in `orca-ui`).

Done when `orca plugin test orca`, `npm run types`, `npm run check` and `npm test` pass.
