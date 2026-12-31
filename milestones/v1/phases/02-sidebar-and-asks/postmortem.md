---
{"verdict": "objections", "security_review": true, "round": 3}
---
## Verdict
objections: 02.4 builds the eleven cards that the owner approved, small and with no turn of their own. Three rules about numbers would show a wrong value or none on real runs, and its first task is too large. Nothing blocks. This round judged only `02.4-chat-cards/plan.md` and the lines about it in `plan.md`; the other parts were judged in rounds 1 and 2.

## Findings
- warning 02.4 T1 does not say how long an agent has worked that is still at work, so the card `waves` has no time or a guessed one / evidence: "Its time runs from `started` to the time of that report file", and "A time is left out in the same way" when something in it cannot be read. An agent at work has no report file. In the run of 07.2 that was open during this review, `T2` works and has none, so the time of its wave and of the part falls away by the rule. The approved card says "51m" with a wave at work, and `waves` nearly always has one. The same holds for an agent that failed or stopped without a report (`fix-1` of plasma v2/23, `T1` of piece 32 of the clean-up) / owner: planner / hint: one sentence: an agent that works or asks counts until now, a stopped one until the time of the run file, a failed one without a report has no time. Say whether that last one hides the time of its part. One row in the table of the test
- warning 02.4 T1 prices a worktree by its whole folder, and Orca gives the same path again to later work, so a card can show the money of another piece / evidence: 21 of the 608 worktrees of Claude agents on this PC were used by two different parts. `23-T1` served phase v2/23 and piece 23 of the clean-up: the folder says $4.73, and by time it is $2.09 and $2.64. `25-T1` says $6.04 for $3.09. A phase with the number of an earlier piece meets this again. C2 cannot catch it, because `apex wave cost` has the same fault / owner: planner / hint: count only the calls between the start of the part's first run and the end of its last; `cost._calls(path, since, main_only, until)` does it, and nothing in `execute/` changes. Not from the `started` of the agent, which moves on while it waits for an answer. Say in C2 what counts where the two differ, and file the fault of `apex wave cost` as an issue
- warning 02.4 T2 does not say whose chats are counted in the price of a finished phase, and the wrong choice gives a wrong number with no sign of it / evidence: the plan names both repositories for the runs, and none for the sessions. For the factory phase, built in Apex with its documents in Plasma, `cost.phase_cost` with the sessions of Plasma gives $94.19 for Apex's runs. With the sessions of Apex, and one of the two chats of that phase asking, it gives $12.52 and an empty `unread`, so the rule "left out when `unread` names anything" does not help. `apex wave cost` takes the sessions of the repository where it is typed (`commands/wave.py:307`), so the measure of C2 has the same trap / owner: planner / hint: "the sessions are those of the repository that holds the documents", one row in the test, and in C2 where `apex wave cost` is typed
- warning 02.4 T1 is two tasks / evidence: it holds the command with its four exits, the reading of agents, waves, times and prices, six cards, the words of the lead, the shape of the facts, the page, 16 samples, a test with eight reds, the guide and the website. An executor is stopped after 90 minutes (`LIMIT_S`). Of the 58 finished tasks on this PC the middle one took 13 minutes and the longest 61; the first tasks of pieces 32 and 33 of the clean-up ran past 90 and were stopped, with nothing handed in. T2 and T3 both wait for T1 / owner: planner / hint: cut where the plan already has a seam. First the facts: agents, waves, times, prices, words, `KINDS`, the six functions, the samples and the table of the test. Then the command: exits, the hash, `show`, `--words-file`, `--pages`, the plain page, the escapes, the guide and the website. T3 needs only the samples and `card.page`. Five tasks stay inside the band
- info the card `merge` can come too early and then never / evidence: the gate reads a review record 32 s (number 141) and 42 s (number 130) after it was posted. Until then a critical pull request says `no review record; owner merges`: asked with that text, `pr.decide` gives 3, so `apex pr wait` ends at once, and `can_merge` is false, so `apex card merge` ends with 1. Writing the body lies between and often covers the gap / owner: planner / hint: in `closing.md`, when `apex card merge` says that the gate has not run again, run it once more after step 5, as that text already does for `apex tags arm`
- info "A hidden element" in 02.4 T3 must not be `hidden` or `display:none` / evidence: tried in Chrome with the rule of the plan. An element with `hidden` got no `transitionrun` when `--foreground` changed; one with no size, and one with `visibility: hidden`, got one / owner: planner / hint: "an element with no size, never `display: none`"
- info an agent can count as asking after it went on by itself / evidence: the run clears `asking` and `ask_since` of a worker that works again (`run.py:1089-1101`), but its entry in `relay` stays without an answer; `T5` of plasma v2/23 ended `done` with such an entry / owner: planner / hint: `asking` needs both, the open entry and `asking` of the worker
- info `file` in the line for Orca is the bare name of the page, never a path / evidence: Orca's own text for these pages says so, and every line that worked has it. The plan writes `file="..."` / owner: planner / hint: write the line once with a sample name
- info the texts of T4 do not say where the command is typed / evidence: T1 says "where `apex wave run` is", but the lead's chat often stands in the main checkout of the other repository, where 07.1 and 02.6 have no run, and the command ends with 1 / owner: planner / hint: "from the part's worktree" in the rule of `executing.md`
- info "0 of 6 findings repaired" is true and reads like a fault / evidence: `findings_cost` gives 6 found and 0 fixed for 02.1, because all six were only worth a thought, and 1 of 32 for plasma v2/25, five of them dismissed as wrong / owner: planner / hint: leave the number out when nothing was repaired, or do not count dismissed ones; the look shows the owner which

## Criteria
- 02.4 C1: 16 states at three widths by eye, two of them in light, and the eleven in the real chat. It can come out false.
- 02.4 C2: cards, turns, agents, states, prices and checks of a real run against its files. It can come out false, but its two prices are measured with a command that has the same two faults: see the findings.
- 02.4 C3: the owner says that they understand each wave without opening a file. It can come out false.
- 02.4 C4: three tests by exit code and a diff that must not name `lib/apex/execute/`. It can come out false.
- C1 of the phase now says eleven cards, as the decision does. The other criteria of the phase and of the other parts are as judged in round 2.

If all four pass, the owner has the cards they approved. What could still be wrong is a price, as said above.

## Checked
**Rounds 1 and 2, in short.** Round 1 had six warnings: a module that Windows lacks in the consent window, the folder for the note of the leading chat, the text of chats in `orca agent list`, texts about the old sidebar, the review of 02.7, the time of a reading. All were closed in the second version. Round 2 had two: "owner merges" is on a critical pull request from its first minute, and the clean-up has 24 pieces, not 33. Both are in the plan now: 02.4 uses `can_merge`, and its rule for the clean-up gives 24.

**Rules of 02.4 tried on real runs of both repositories** (201 run folders):

| Rule | Result |
|---|---|
| Agents of a part, repairs once for each run, closes left out | 07.1: 7 tasks and 4 repairs, "Four repairs", as drawn. Right |
| The end of an agent is the time of its report file | 07.1: 5.5, 13.2, 11.4, 7.2, 4.3, 28.9 and 16.1 minutes, as drawn. Right |
| Time without counting twice | 07.1: 140 minutes, against 157 added up. Right |
| Repairs in one worktree priced once | 07.1: three in one folder, $2.91 together; the part $12.52, the same as the workers of `apex wave cost`. Right |
| A worktree belongs to one part | Wrong for 21 of 608 |
| An agent's time when it has no report | Not said; 07.2 and others |
| "The checks are still red after ... repairs", "Its repairs are used up" | All 10 runs with these endings begin with the two texts, and the last `integrate` step has no conflict. Right. The limit is two today, so the card will often say two and not three |
| Who read | All newest closes give one or two Claude seats, and Gemini where it ended well; a Gemini seat that was stopped is not named. Right |
| Pieces of a clean-up by folder or branch | 24. Right; 23 repairs, as `research/heal-pull-requests.md` has |
| The pull request in the row `closed` | Right for the rows `PR <address>`; others give no number, as the plan wants |
| The price of a finished phase | Right with the sessions of the documents' repository: $103.07 with both repositories, the drawing has $103.02. Wrong with the others |

Also ran: `can_merge` and `pr.decide` on both texts of the gate; the times of record and gate for numbers 130 and 141; the change of `--foreground` in Chrome; the text of each state of the settled page against the tables of T1 and T2. Read: Orca's rules for pages in a chat, and the places in the skills that T4 changes. The table `ROWS` is read by the test of the guide, which T1 names.

`unproven`, with how far I got:
- That the lead puts the line alone in its reply, and takes no turn for a card (said so by the text of T4). C2 looks at it in the first real run.
- That Sonnet writes `did` in words the owner understands (said so). C3 looks at it.
- How Orca itself changes `--foreground` when the theme changes (read: Orca says that it updates the names live). Tried only with a change made by a script.

## Needs from the owner before executing
None.

## Not found wrong
- Intent: both decisions about the cards are kept. Eleven kinds, one line for the ones that need the owner, only the plan with its parts, a click only on `waves` and `built`, the words and the numbers in the places of the settled page.
- No turn of its own: each place in T4 is a turn that comes anyway, and the second call for the words of a wave is in the same turn.
- Never twice: the name of the page with its hash works without a new file of state. A call without words prints nothing the second time, so other words cannot show the same waves again.
- The answers of the code to `research/cards-input.md` hold: `report.py` passes over a key it does not know, `apex wave cost` gives sums by role, and no run file says "usage limit".
- Nothing to cut. Two rows for more than eight parts, folded waves and the light look come from the settled page or from a real phase (the factory has ten parts). `not_built` leaves out what nobody asked for.
- One function knows the host, and nothing is built for another one.
- No text of a question reaches a card, and titles go in as text and not as markup.
- The lines about 02.4 in `plan.md` agree with its plan: eleven cards, four tasks with one large, the look as the only step of the owner, the files. With a fifth task the row of the costs changes.
- `security_review` stays true for the phase because of 02.2 and 02.6. 02.4 touches none of these paths.
