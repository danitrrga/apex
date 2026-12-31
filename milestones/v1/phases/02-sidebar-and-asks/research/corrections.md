# Corrections, ready to apply

Applied on 2026-12-31, after the owner's "Yes, all four (recommended)" (item 74 of their bot). C3, C5 and C6 went in as written here. A second claim check then changed C1, C2, C4, C5 and C7, and S2, S3, S6 to S9 again: the files themselves are right, this list is the record of the first round. The look did not change. Where the faults were found: [`claim-check.md`](claim-check.md), [`../premortem.md`](../premortem.md).

## `context.md`

### C1

Waits for: the owner's yes to going back. The claim check: the title goes in `plan.py`, 07.3 does not read it, the guide lists no task keys. Settled with the factory chat on 2026-12-31.

Old:

> - Two small changes in Python (the price table as a data file, the optional title of a task) are one pull request of their own, and it goes in first. Agreed with the factory phase: none of its subphases 07.1 to 07.5 changes `cost.py` or `plan_form.py`, and its branch takes master in before each part. In `docs/agent-guide.md` only the lines about the plan form change. Once merged, that phase is told the name of the title's field, which its 07.3 reads.

New:

> - Three small changes in Python are one pull request of their own, and it goes in first: the price table as a data file (`cost.py`), the optional `title` of a task (the list of task keys in `lib/apex/plan.py`, with the template, the planner's text and the tests), and a note of which chat leads the phase, by Orca's id, written by `apex stage` and the commands that make or take a phase (`state.py`). None of the subphases 07.1 to 07.5 of the factory phase changes these files, and its branch takes master in before each part. Only the reader of this phase uses the title. An installed Apex refuses a key it does not know, so a plan carries `title` only once the change is merged and installed everywhere it is checked, and the guide says so.
> - `skills/execute/SKILL.md` and `skills/heal/SKILL.md` are also changed by 07.4, in the text about issues. This phase stays out of that text; whoever merges second takes master in and keeps both. Agreed with the factory phase.

### C2

Waits for: the owner's yes to going back. 07.3 measures itself with `apex panel`. Agreed with the factory chat.

Old:

> `panel.py` stays unchanged until the new page no longer asks it.

New:

> `panel.py` and its output stay unchanged until the new page no longer asks it and the pull request after 07.4 is merged, which brings 07.1, 07.3 and 07.4 to master. Then a pull request of its own removes it, with its line in the test `read by today's commands`.

### C3

Waits for: choice 3, Orca's rows. "The only way" is not proven, and Orca's own rows stay. With 3b the words after "above it" go.

Old:

> - A card is a page that the orchestrator shows in its own reply, the only way in Orca 1.4.316.

New:

> - A card is a page that the orchestrator shows in its own reply, the way that was found for Orca 1.4.316. Orca's own row for the mail of a run stays above it, and Apex gives that mail a subject a person can read.

### C4

Waits for: the owner's yes to going back. Orca lists a chat that ended with a question as `done`, so its state alone says nothing about waiting. See `waits-for-you.md`.

Old:

> - A time beside the word of a state says how long that state has lasted.

New:

> - "Waits for you" is worked out and written by nobody: the leading chat of an open phase is idle, or an agent has a question and that chat has ended its turn, or a pull request is the owner's to merge. What cannot be read stays away; the page never says that nothing waits.
> - A time beside the word of a state says how long that state has lasted.

### C5

Waits for: choice 2, old heals. Only one of 16 heals can be found by the name of its branches. With 2b the last two sentences become: "A heal without them shows its name and its date."

Old:

> one line for each heal, one dot for each merged repair, on the same days. A click shows its pull requests.

New:

> one line for each heal, one dot for each merged repair, on the same days. A click shows its pull requests. They come from the names of the branches and from one line in the heal's `status.md`, which the heal skill writes at the close. For the closed heals that line is written once, from `research/heal-pull-requests.md` (130 pull requests in 14 of 16 heals); a heal with none proved shows its name and its date.

### C6

Waits for: choice 4, what holds the phase open. Success 1 and 2 had no way to be met. With 4b this line is left as it is.

Old:

> 7. **The bar over the message box** does not hold the phase open.

New:

> 7. **What does not hold the phase open.** The phase with subphases of line 2 is the first real one that runs after the page is live. If nothing fails or stops in it, that case counts as seen on the sample data. The consent window is judged on the owner's Linux machine, when they next use it.
> 8. **The bar over the message box** does not hold the phase open.

### C7

Waits for: the owner's yes to going back. Nothing checks the types today, and a close over two repositories mixes them (apex issue 134).

Old:

> The last two need nothing from the others and may go first.

New:

> The last two need nothing from the others and may go first. The reader brings the type check of `orca/` and `orca-ui/` and the job that runs it, before any test is left out because of a type. The parts in the design plugin and in Plasma have pull requests of their own, and the plan says how their close is recorded apart from this one (issue 134).

### C8

Waits for: nothing. New files of the research.

Old:

> - `research/council-approach.md`: two Gemini seats on the approach, what was checked, what changes, what was not taken, and the parts in order.

New:

> - `research/council-approach.md`: two Gemini seats on the approach, what was checked, what changes, what was not taken, and the parts in order.
> - `research/claim-check.md`: every claim of this file against the code, and what the change touches.
> - `research/waits-for-you.md`: where "Waits for you" comes from, and what a Gemini seat broke.
> - `research/heal-pull-requests.md`: the merged pull requests of the closed heals, each with where it stands.

## `research/panel-shape.md`

### S1

`rows[].closed` of a heal; `cancelled`.

Old:

> | Day a phase was closed | `rows[].closed` | Written: the `stage` rows of `audit.tsv` |

New:

> | Day a phase or a heal was closed | `rows[].closed` | Written: the `stage` rows of `audit.tsv` for a phase, the `Closed:` line of `status.md` for a heal. A heal that was given up has the same line, so it is `done` and never `cancelled` |

### S2

The state of the lead.

Old:

> | State of the orchestrator, and since when | `lead.state`, `lead.since` | Worked out: `orca agent list` has the state of each chat by its session id, and the run names that chat. **To prove:** which state Orca gives a chat that ended its turn with a question |

New:

> | State of the orchestrator, and since when | `lead.state`, `lead.since` | Worked out, by [`waits-for-you.md`](waits-for-you.md). `orca agent list` has the state of each chat by Orca's id. `done` there means that the turn has ended and nothing of the chat runs in the background, so on an open phase it is `waiting`, since the chat's `updatedAt`. A chat that is gone from the list is `stopped`. While a chat works Orca gives no start of that state: `since` is `null` |

### S3

Which chat leads.

Old:

> | Phases at work, also from the main checkout | `active`, `view` | Worked out: live runs, and the files of the sessions bound to a phase. Nothing joins them yet (issue 135) |

New:

> | Phases at work, also from the main checkout | `active`, `view` | Worked out: live runs, and the files of the sessions bound to a phase. Nothing joins them yet (issue 135). Which chat leads is a new note of `apex stage` ([`waits-for-you.md`](waits-for-you.md)) |

### S4

Where a question is read.

Old:

> | "07.2 has a question" | an agent with `state: asking`, `asked` | Written: `asking` and `ask_since` of the worker in the run's `state.json` |

New:

> | "07.2 has a question" | an agent with `state: asking`, `asked` | Written: `asking` and `ask_since` of the worker in the run's `state.json`, and not in `apex wave list --json`. Only a run with an orchestrator writes them, and only for a question that a worker asked. A usage limit or an error that Orca reports is not one |

### S5

The name before the rename.

Old:

> | Checks and pull requests | `prs[]` | GitHub. Merged ones are not read today |

New:

> | Checks and pull requests | `prs[]` | GitHub, by the name of the branch. Merged ones are not read today. Branches from before the rename begin with `fwx/`, later ones with `apex/`: both are read |

### S6

Repairs of a heal.

Old:

> | Repairs of a heal | `prs[]` of its row | Worked out from the branch name (`apex/vN-heal-NN-...`), only for heals that ran as runs. For the others **missing**: a heal should write down its pull requests |

New:

> | Repairs of a heal | `prs[]` of its row | Worked out from the branch name (`apex/vN-heal-NN-...`), which finds one heal of 16. The others need the line `Pull requests: 554, 555, danitrrga/apex#71` in `status.md` ([`heal-pull-requests.md`](heal-pull-requests.md)). In the sample one heal has them and the others have none |

### S7

Events of a run.

Old:

> | What happened | `events[]` | Written in `audit.tsv` and the runs. Today as text, not as codes |

New:

> | What happened | `events[]` | Written in `audit.tsv`, with times. The events of a run are text without a time, so until the new loop writes codes only its start, its questions and its reports are shown, from their own times |

### S8

The small changes.

Old:

> 4. The price table: one data file for Python and TypeScript, in this phase.

New:

> 4. The price table: one data file for Python and TypeScript, in this phase.
> 5. Which chat leads a phase, by Orca's id: a note that `apex stage` writes, in this phase.

### S9

Who the question is for.

Old:

> So the line says that a subphase has a question, and "Waits for you" shows only when the orchestrator's own chat waits.

New:

> So the line says that a subphase has a question, and it becomes "Waits for you" when the orchestrator has ended its turn and the question is still open.

### S10

The sample.

Old:

> The page is built against [`panel-sample.json`](panel-sample.json).

New:

> The page is built against [`panel-sample.json`](panel-sample.json), whose names are invented.

## `research/council-approach.md`

### R1

`research/council-approach.md`: `orca agent list` is a program too.

Old:

> No program is started every few seconds except the one for `alive`.

New:

> No program is started every few seconds except `apex wave list` for `alive` and `orca agent list` for the leading chat.

## The decisions, once the owner answers

Their words go in as lines of `## Decisions`: the old heals, the rows of Orca, and what holds the phase open. The two sentences of C5 and C6 then only point there.

## What the plan must still answer

- The new page reaches the real Orca only when the pin of Apex moves, which Plasma refuses while a run is open.
- `orca-ui/build.mjs` compares only the script and the style of the bundle; a font file would go unchecked.
- The texts that describe the sidebar change with the page: `docs/agent-guide.md` (27-28, 518-529, 575-589), `README.md`, and two pages of the website.
