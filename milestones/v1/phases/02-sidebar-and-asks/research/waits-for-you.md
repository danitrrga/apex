# Where "Waits for you" comes from

Third draft of 2026-12-31, after a Gemini 4 Neon seat, the second pre-mortem and the second claim check. The owner said yes to "Idle" and to what it cannot tell apart ("3, yes"). That a heal without runs and a phase on another computer show nothing is told at the stop.

## The rule

**"Waits for you"** shows when something is known to wait for the owner:

1. The leading chat is idle, and one of these is on disk: the checks before the building are finished and nothing has started; the newest part is in its review; the newest run has stopped (this one says "Stopped", as drawn, and counts the same). A run has stopped when its file says `failed` or `needs-owner`, or when it still says `active` and its process is gone (`alive` is false): a cut run looks like that.
2. Orca lists the leading chat as `blocked` or `waiting`: it stands at a prompt that needs a person.
3. An agent has a question that is still open, and the leading chat has ended its turn. Since when: `ask_since`. Until the question reaches the chat this is early.
4. A pull request is the owner's to merge, also when the phase is closed: the gate says "owner merges", its review has passed, the checks are green and nothing conflicts. While the review still runs it does not count, although the gate says the words from the first minute. Since when: the status that says the review is valid. The merge step shows it.

**"Idle"**, with its time, in the quiet colour, shows when the leading chat is idle and none of these is known: a talk that rests, or a chat that waits for the mail of another agent. A question that the chat asked in plain words shows as this too. A click opens the workspace, as always.

**Nothing** shows when the leading chat is not known or could not be read. The page never says that nothing waits.

It goes away by itself, because every fact in it does. Nobody writes a mark or removes one.

## Which chat leads

The newer of these two:

- The one that the newest run names (`flags.orchestrator` in its `state.json`). All 71 runs of heals on this machine name it too, so a heal with runs shows this line like a phase. A heal without runs does not.
- The one that last ran `apex stage` on the phase or its part. It leads before the first run. A new chat that takes the phase over leads from its first `apex stage` or its first run on; until then the old one still shows. Only the leading chat runs that command. It notes Orca's id and Claude Code's id of the chat in a small file of its own under Apex's git folder, not in the sessions folder, which `cost.py` and `cancel_phase` read. Without `ORCA_AGENT_SESSION_ID` it notes nothing. In a first discuss, before any `apex stage`, no chat is known and nothing shows.

A chat that only makes a phase, or is tied to one by `apex session`, is not noted: Wayfinder makes phases that it does not lead.

## What was seen

- With only subagents at work, a chat whose turn had ended was listed as `working` by `orca agent list` and as `done` by `orca agent read`, in every one of more than 20 looks over 5 minutes. The same was seen on another chat whose `apex wave run` was alive. So `done` in the list means idle, and `done` in the read means that the turn has ended.
- `updatedAt` of a chat stood at the end of its turn, moved on while its subagents worked, and stays for days on an idle one.
- Orca was restarted for an update (to 1.4.321): the idle chats were all in the list again, as `done`. The `updatedAt` of some had moved back by up to an hour, so an "Idle" time is about right and not exact.
- `orca agent read` gives the state of the last turn and no time. It is asked only while a question is open, and only its state is kept: the text of the chat never reaches the page.

## To try first, in the reader

- The three commands from the worker of the plugin. Until now they ran in a shell.
- What a chat that is not in the list means: until that is seen it is "not known", and not "stopped".

## Rejected

- **A mark that Apex writes.** The Gemini seat broke it in nine ways. A run writes a `stage` row by itself when it fails, which would have hidden an open question; the approval of a part writes nothing on that part; a phase is closed seconds after the owner is asked to merge.
- **"Waits for you" for every idle chat** (the second draft). It would stand for days on phases that wait for nobody.
- **Reading who spoke last in the chat's file.** Mail and Orca's notices stand there like the owner's words, in at least four forms.
