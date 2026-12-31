# What the plan of 02.4 takes in

By the orchestrator, 2026-12-31, after the owner saw a card in the real chat and chose the new look. The decision is the line in `../context.md` that begins "The cards in the chat get more to read and stay low". The reference is the new `../demo/settled/chat-cards.html`. What the trial showed is in `trials.md`.

## Settled

1. **Eleven cards.** Some waves are done; a part is built; a part is merged (by GitHub, not by the owner); the phase is finished; a clean-up (heal) is finished; the plan is ready; a question; a part ready to look at; a pull request that is the owner's; a part that does not get finished; everything stopped.
2. **None costs a turn of its own.** The rule of the first plan stays: only at a turn the orchestrator takes anyway.
3. **A click opens a wave** with its agents, inside the page, without network. The other cards do not open.
4. **The colours.** The page uses names of its own for its colours and never sets a name that Orca uses (`--card`, `--muted`, `--border`, `--background`, `--foreground`). Dark or light follows the computed colour of `--foreground`, also when the theme changes while the chat is open. The setting of the system is not asked: in the trial it was light and the chat dark.
5. **What is not known is left out and leaves no gap:** a price, a time, a sentence.

## Where the words come from

Recommended; change it only with a reason that the code gives.

- **What an agent did:** one new optional key in the report an executor hands in, `did`: one sentence in plain words of what works now, at most about 90 characters, no file names. The executor's text asks for it, and the form of the report takes it. A report without it is as valid as before, and the card then shows only the title.
- **The name of a wave:** the title of its task when it has one task. With several, the lead may give a name and a sentence for each wave with the command (a small file or stdin), since it has just read what the wave did. Without them: the titles of its tasks one after the other, cut at two lines, and no sentence.
- **Repairs** stand together as the last column, "Four repairs", when more than one round repaired.
- **The title of a task:** `title` of 02.1, else the heading in the plan, else the id.
- No text of a chat or of a question goes on a card.

## Look at again

- The heading of T1's list of kinds, the table of facts by kind, the tests and the reds.
- T3: the plan that is ready is shown by the `premortem` skill, whose text `skills/premortem/references/stop.md` holds. A heal has no such command today; the card for a finished heal goes where the heal skill closes (`skills/heal/SKILL.md` step 8), which the factory phase changes too in its text about issues: one sentence, and whoever merges second keeps both.
- The end of an agent is the time of its report file (nothing else writes it).
- Prices of repairs that shared one worktree belong to the group, not to one agent.
- The cost line for the owner in `../plan.md`, if it changes.
