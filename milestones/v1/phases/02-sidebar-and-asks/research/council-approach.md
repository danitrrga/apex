# The council on the approach, 2026-12-31

Two seats, both Gemini 4 Neon at high effort, each blind to the other and to the lead's own view. One read the page and its hosts, the other the data and the order of the work. Each was asked a second time about its serious points. The factory phase of Plasma (v2/07) was asked about the reader. No code was written. The look was not a question.

## What changes

1. **The reader is built in this phase, now.** Both chats had said that it must wait for the factory phase. The owner's phases stay on today's build loop until subphase 6 of that phase, so a sidebar has to read today's files until then anyway, and the new loop will write the same files with the same meaning. The factory phase agrees and leaves only the move of the file to its subphase 7. Its conditions:
   - whether a run lives is asked of `apex wave list --json` (`alive`), since Node cannot see Python's lock (measured: 0.42 s for 176 runs);
   - one price table: `PRICE` of `cost.py` moves to a data file that both read;
   - the reader is functions that take a folder and give the shape, without Orca in them, in a file of its own, with types that Node can strip;
   - `apex panel` stays as it is until the page no longer asks it.
2. **The reader runs inside the plugin's worker.** The programs started every few seconds are `apex wave list` for `alive` and `orca agent list` for the leading chat, side by side (0.3 and 0.5 s), and `orca agent read` (0.4 s) only while a question is open. Git is asked when a branch has moved. Files of a phase every few seconds, transcripts by what was added since the last look (measured: 344 MB of the largest heal in 0.7 s once, their sizes in 2 ms), GitHub every half minute.
3. **The shape gets smaller**, see `panel-shape.md`. Left for later: the price over time, reason codes, accepted goals. The checks move to their pull request.
4. **A card for each wave costs a turn of the orchestrator**, and commit `e71bd8b4` had removed the wave message for that reason. There is no way around it in Orca 1.4.316. This was not said when the owner chose it, so it goes back to the owner with a third way: one card with a row for each wave since the last one, at the turns that happen anyway.
5. **The page keeps the last picture when a read fails**, with its age. Today it goes blank (`orca/src/worker.ts`, `read`).
6. **The dots of the clock are grouped** into at most 48 steps for each agent. Orca takes 256 KiB in one push; 200 agents with 400 times each are about 860 KiB.

## What stays

React and esbuild in `orca-ui/`, `lucide-react`, the hidden panel that keeps running, the status chip, a versioned shape with `null` for what is not known, codes instead of sentences.

## T3 Code

It has no place for a panel of a plugin: the kinds of its right side are a fixed list (`apps/web/src/rightPanelStore.ts`), and the plugin proposal (pull request 40222) is open and conflicts with its main branch. It shows pages of an agent inside a thread, so the cards could go there. For now only the seam is kept. The adapter has seven functions: hear of a new picture, load another item, refresh, open an agent, open a report, open a link, know the theme.

## What of the prototype goes over

The style sheet, the drawing of map, ticks, clock and tabs as typed React components, the geometry check. Not: redrawing the whole page, the leftovers of rounds 9 and 10, the fixed time zone, the milestone name written into the list of the heals.

## What really happens on this machine

Of 176 runs: 33 have a unit twice after a repair or a restart; all 753 finished agents have lost their workspace; several runs ended because Orca was away. So: the start of an agent is taken from its first sign of life, a unit counts once, a click on a finished agent opens its report. Of 9 finished phases, 5 have no run on this machine, so their view has names and dates and no agents, and pull requests only where the branch has the phase's name (one of the five).

## The parts, in order

1. The small Python pull request (the price table, an optional `title` of a task, the note of the leading chat), then the reader and its shape. To look at: its output for a real phase beside the sidebar of today.
2. The new page over it, with the list and the heals; the old page goes.
3. The cards in the chat, as the owner decides on point 4.
4. The decision page, in the design plugin.
5. The consent window, in Plasma, on Linux.

Parts 4 and 5 are pull requests of their own, need nothing from the others and can go first. One seat would take them out of the phase; the owner folded them in, so they stay as parts.

## Not taken

- Dropping `lucide-react`: it saves a few kilobytes and costs copied icons. The seat took it back.
- A plain message for each wave instead of a card: it costs the same turn. The seat took it back.
- Finding a workspace by project and folder name: the full path works today, and the data does not leave the machine.
- Judging whether a run lives by its process number: it lies after a restart on Windows, and `apex wave list` knows better.

## Not checked

The real Orca with the new page, which state Orca gives a chat that ended with a question, a click that opens one chat among several, the consent window on Linux.
