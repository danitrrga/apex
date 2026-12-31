# The trials before anything is built on them

What was tried in the real Orca 1.4.316, by the lead, and what was seen. The list is "To try first" in [`../plan.md`](../plan.md).

| Trial | When | Seen |
|---|---|---|
| One card in a real chat, made by a few lines of Python that put facts into the drawn page | 2026-12-31 | The page is made (148 KB, with both fonts inside) from the run file of 07.1 and the headings of its plan, and looks as drawn in Chrome at 720 px. Shown in the lead's chat: **it works**, the owner sent a picture of it. It stood there in white although the chat is dark: the system's light setting is not the chat's. The card has to read the colour of `--foreground` |
| `orca agent list`, `show` and `read` from the plugin's worker | 2026-12-31, with the owner's yes | **All three work**: 0.19, 0.18 and 0.31 s for 13 agents, on Node 24.23. `list` gives `state`, `updatedAt`, `orcaSessionId`, `worktreeId`, and also `title` and `lastAssistantMessage`, which `lead.ts` cuts away |
| An import that ends in `.ts` in the worker | the same | **Works** |
| A font inside the style sheet, in the panel | the same | **Works**: Geist Mono as data showed in the real sidebar |
| A report under the git folder of the main checkout, in an editor tab | the same | **Works** with `editor.open`, workspace of the main checkout and a path like `.git/apex/runs/<run>/reports/<unit>/report.json`. It opens out of sight: a `workspace.open` of the same workspace after it brings the owner there |
| A click on a working agent | the same | Its own tab cannot be opened. An agent of Apex is a chat, `agents.list` gives it `terminalId: null`, and `terminal.focus` takes only terminals. `workspace.open` works in 13 ms and shows the tab last used there, which in a new workspace is an empty terminal beside the chat |

## What 02.3 takes from them

- A click on an agent: with a `terminalId` from `agents.list`, `terminal.focus`; without one, `workspace.open`. Never the first terminal of `terminal.list`, as today's worker does: in the workspace of a chat that is an empty shell.
- A click on a finished agent: `editor.open`, then `workspace.open` of the same workspace.
- The report is JSON and hard to read for a person. The page shows what matters of it already; the click stays for who wants more.
- The text to Orca asks for one thing more: a way for a plugin to show the tab of a chat.
- Loading the working copy takes the place of the installed sidebar. After `orca plugin dev unload` the installed one comes back as `pending` and needs its approval again (`orca plugin enable`).

## What 02.4 takes from the first one

- The drawn page sets `--card`, `--muted` and `--border` on `:root`. Orca gives those names to its own theme and says never to set them there. The card needs names of its own.
- A wave without a known price keeps an empty column on the right. The card must close it.
- The drawn titles are short. The headings of a real plan are longer and are cut with dots after about 45 letters at 720 px. A task's `title` (02.1) repairs that for new plans.
- A run keeps when a worker started, not when it ended. The time of its report file is the nearest known moment.

## How Orca shows the title of a mail

Read on 2026-12-31 in the code of the installed Orca, not tried on the screen: a mail in a chat becomes one text of its title and then its body, in that order. A readable title is therefore the first thing in the row, and 02.7 is built.
