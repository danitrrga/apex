# The trials before anything is built on them

What was tried in the real Orca 1.4.316, by the lead, and what was seen. The list is "To try first" in [`../plan.md`](../plan.md).

| Trial | When | Seen |
|---|---|---|
| One card in a real chat, made by a few lines of Python that put facts into the drawn page | 2026-12-31 | The page is made (148 KB, with both fonts inside) from the run file of 07.1 and the headings of its plan, and looks as drawn in Chrome at 720 px. Shown in the lead's chat: **it works**, the owner sent a picture of it. It stood there in white although the chat is dark: the system's light setting is not the chat's. The card has to read the colour of `--foreground` |

## What 02.4 takes from the first one

- The drawn page sets `--card`, `--muted` and `--border` on `:root`. Orca gives those names to its own theme and says never to set them there. The card needs names of its own.
- A wave without a known price keeps an empty column on the right. The card must close it.
- The drawn titles are short. The headings of a real plan are longer and are cut with dots after about 45 letters at 720 px. A task's `title` (02.1) repairs that for new plans.
- A run keeps when a worker started, not when it ended. The time of its report file is the nearest known moment.
