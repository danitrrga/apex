# Context: 01-orca-sidebar

## Intent
<What the owner wants and why, in the owner's words.>

## What success means
<In words, what is true if the work worked. The planner turns this into measurable criteria.>

## Decisions
- The sidebar plugin comes before any dashboard or factory: the factory waits for a server that does not exist yet, so this phase is day-to-day tooling only. Owner: "instead of building the dashboard we build the sidebar plugin of fwx in orca ... we dont need the factory yet". Rejected: the full factory dashboard now; the factory itself now.
- v1 views: the live wave view (each worker: role, model, working/waiting/done, last tool call, time and cost so far, a click opens its terminal), the session and roadmap with the phase's cost so far, and the phase's PRs with the review gate (gate state, checks, armed, what needs the owner, with its actions), plus an activity log like marshal's Activity screen (a newest-first log of what happened). Owner: chose the three views; "also the activity monitor would be cool", "activity log nicely like he has". Rejected: the inbox of worker questions for v1; a CPU and memory monitor like Fleet Monitor.
- The look and the engineering reuse marshal-factory-v2's patterns (MIT, commit 641b310a): no design system of our own, no extra machinery; as clean and well engineered as his. Owner: "lets reuse his patterns of design aswell i dont want to complicate our approach, we have to make it as clean and as nicely engineered as his". Rejected: a more complicated approach.
- Marshal's patterns lead the look; the identity phase's sidebar drafts (v2/06-identity: the bento layout in black, white and grey with pink, D10-D38) are dropped for this sidebar. Owner: "marshals patterns we dont want what we did in identity phase draft". Rejected: marshal's structure in the identity palette.
- The panel may bundle React (and his component patterns) where needed, because it has to look perfect; Fleet Monitor is not the model. Owner: "yes react bundled if necesary bc i want it to look perfect but not fleet monitor". Rejected: plain ES modules with no bundler, like Fleet Monitor.
- A PR row has its actions in the panel: open it on GitHub, arm it (`fwx tags arm`), re-check the gate, and Merge for a PR that waits for the owner (critical or owner-merge), run as the owner when he presses it. Owner: "Q3. c" (after first answering "nope, not needed right?"). Rejected: open on GitHub only; the fwx actions without Merge.
- The sidebar follows the Orca workspace in view: it shows that workspace's phase, and nothing elsewhere. Owner: "Q2. a". Rejected: every running wave and open phase across projects.

- The look is Rail, thin and compact: one line in the left gutter through every view, number plates, lanes for agents, and data drawn (a pulse of tool calls, a map of the run, a cell a check, time bars) instead of written. Three views: Wave, Plan, PRs. Owner, on the two list versions: "i dont like the A and B they are too basic you completely aborted the previous approach [...] i liked the identity that you were building even though it got a bit too much in the end lets try to land something nice and consistent"; "not smaller splicitly, but take less space be more minimal and subtle pls"; "you overused text maybe lets try to bring a bit more innovative compoennts". Rejected: Rail as a thick transit line ("not a subway map"); the plain quiet list; the isolated Gemini prototype; "Terminal" and "Instrument" (`demo/identity/`); the Activity tab.
- The sidebar shows only what matters in daily use; the rest is one press away or gone, and a whole view is proposed for removal, never removed silently. Owner: "he has to think clearly of which info is relevant or not in a daily use, we dont want to make the UI overly dense". Rejected: every known fact in every row (role, model, time, cost, checks, tags).

- One phase with parts: the planner cuts the plan into parts reviewed separately, so a working sidebar lands after the first part. Owner: picked "One phase, with parts" (the first part named as the base: the Windows fix, loading, a fast data command, the look, with session and roadmap). Rejected: one phase with one review at the end; a heal; plain Claude.

## Assumptions
- The panel is a React app bundled into static files for an `ui: "html"` panel, built from a committed build step, its colours from Orca's `--orca-*` theme variables so it follows Orca's theme; marshal's components are reimplemented under `referent:` headers, since the provenance of his job page (ported from "devl") and of his `ui/` (the coss registry) carries no licence in his repo.
- The worker gets its data from one new fast `fwx` JSON command made for the panel, not by stitching `session`, `wave list` (4-6.5 s) and per-PR `pr status` calls; live agent state comes from Orca's own `agents.list` and `agent.status.changed`, the last tool call from the `agent.tool.after` hook.
- The worker starts `fwx` in a way that works on Windows (`fwx.cmd` cannot be started by `execFile` without a shell) and opens the panel through Orca's real CLI (`orca.cmd`/`orca.exe`, not the missing `orca-ide`).
- The plugin's tests run in fwx's CI, and the doc stops saying forge loads the plugin unless forge is made to load it.
- The work is UI by its nature: what the owner sees in Orca's sidebar.
- The plugin stays in fwx's `orca/` and grows the existing fwx-session plugin rather than starting a second one.

## Surfaces
<`ui` and `security`, each listed only if the work touches it.>

## Approved UI
<Paths to the settled pages in `demo/settled/`, one `<name>.html` per screen, component or flow that is UI, or a line `none: <screen>: <the owner's words>` for a screen that needs none. The planner and the executors read them.>

## Research
<Paths to `research/<topic>.md`, one line each with what it answers.>
