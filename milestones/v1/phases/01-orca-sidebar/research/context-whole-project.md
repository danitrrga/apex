# Whole project: fwx's Orca plugin, its history, the gate, and where this phase sits

Extraction only, read 2026-12-21. `FWX/` = `~\dev\Projects\forge\plugins\fwx`, `FORGE/` = `~\dev\Projects\forge`. Sources are `path:line`, a commit hash or a PR number.

## Components

**fwx's own repository** (`FWX/AGENTS.md:6-16`, layout): `bin/fwx`; `lib/fwx/` (routes.py, commands/, core/, execute/, config.py, state.py); text for agents (`skills/ agents/ playbooks/ templates/ data/`); `gate/ .github/`; `orca/` ("the Orca plugin (status chip and Session panel)", `AGENTS.md:15`); `forge-plugin.json`; `permissions.json`; `tests/` (plain scripts, run by `.github/workflows/checks.yml`). `origin` is `https://github.com/danitrrga/fwx.git`.

**The Orca plugin today** (`FWX/orca/`, 845 lines in all):
- `orca-plugin.json`: id `fwx-session`, version 0.1.0, `engines.orca >=1.4.259`, `execution: trusted-worker`, `main: src/worker.ts`. Contributes one event (`workspace.changed`), one status bar item `session` (text `fwx`, icon `hammer`, command `open`), one panel `session` (title "Session", `entry: panel.html`, `ui: html`), one command `open`. One capability: `workspace:read`.
- `src/worker.ts` (120 lines): every 5 s (`EVERY_MS`) and on `workspace.changed` it finds the workspace in view, skips a remote one, runs in that folder `fwx session --json` and then `fwx phase list --json` and `fwx wave list --json` (4 s timeout each, `worker.ts:11-12,52-61`), builds a `Snapshot`, calls `statusBar.update` and `orca.panels.post('session.changed', {snapshot})`; answers the panel's `session.get`. The `open` command runs Orca's own `orca-ide plugin open local.fwx-session --panel session` (`worker.ts:14-34`).
- `src/session.ts` (243 lines): `Snapshot` type (project, stage, progress, branch, milestone, phase, part, parts, `phases[]`, `partList[]`, `activeRun`, `flow[]`), `parseSession`, `parsePhases`, `parseWaves`, `flowRows`, `chipText`, `tooltip`. `src/protocol.ts` (15 lines) and two test files (`session.test.ts`, `worker.test.ts`, 367 lines) run with `orca plugin test`.
- `panel.html` (100 lines): one HTML panel, colours from `--orca-*` variables, no clicks (`research/orca-surfaces.md` row "What fwx has now", in `FORGE/.apex/milestones/v2/phases/06-identity/research/`).
- Documented in `FWX/docs/agent-guide.md:475-478` ("Orca plugin. ... a status bar chip for the workspace in view ... and a 'Session' panel. Load it with `orca plugin dev load <plugin folder>/orca` ... Its tests are `orca plugin test` and `orca plugin check`; `fwx` must be on Orca's own `PATH`").

**What the plugin reads, all from fwx commands** (nothing pushes; all poll): `fwx session --json`, `fwx phase list --json`, `fwx wave list --json` (`lib/fwx/execute/run.py:283` `listing_json`: per run `run, part, branch, state, pid, alive, step, started, orca_run, waves[], done[], workers[] {unit, role, state, released, line}, events[] (last 8), result`; worker `started` and `model` are still dropped at `run.py:296`). Other readers that exist now: `fwx pr status N` / `fwx pr wait N` (`lib/fwx/commands/pr.py`, guide section "fwx pr"; status comment, severity and tags the gate gives, what is owed, table of checks) and `fwx wave cost --phase D [--json]` (`routes.py:75`; guide: "prints what a phase cost per role for both budgets ... in at most 8 `cost:` lines ... saved in the phase's `research/cost.json`; exit 2 with no run of the phase, 77 when no Claude token could be read").

**fwx's own `.apex/`** (`FWX/.apex/`, untracked in fwx's repo: `git status` shows `?? .apex/`): `project.md` (template text), `milestones/v1/milestone.md` (template, `# Milestone v1: <name>`, Goal and Scope empty), `milestones/v1/phases/01-orca-sidebar/context.md` (template, every section empty) and `audit.tsv` (header row only: `date kind sha detail rc`). No `adr/`, no `research/` before this file.

## Severity and who merges a change under `orca/`

`FWX/.github/tags.json` (read from the base branch; `unmatched: medium`). I ran `fwx.core.tags.path_tags` and `classify` on the paths with the catalogue in force:

| path | tags |
|---|---|
| `orca/panel.html`, `orca/orca-plugin.json`, `orca/tsconfig.json`, `orca/src/*.ts`, `orca/src/*.test.ts`, any new `orca/*.css` or new `orca/src/*.ts` | none: `unmatched`, so **medium** (`orca/panel.html matches no tag`) |
| `orca/README.md` (or any `*.md`, `*.png`, `*.svg`) | `area:docs`, low floor |
| `lib/fwx/commands/*.py`, `lib/fwx/routes.py`, `tests/*.py` | none: medium |
| `lib/fwx/execute/**` (e.g. `run.py`, `cost.py`), `lib/fwx/core/**`, `config.py`, `plan_form.py`, `state.py`, `plan.py` | `area:fwx-engine`, **high** |
| `.github/**`, `gate/**`, `lib/*`, `data/tags.default.json`, `forge-plugin.json` | `area:gate`, **critical** |
| `AGENTS.md`, `.claude/**`, `SKILL.md` | `area:agent-config`, medium; `agents/ skills/ playbooks/ templates/` `area:prompts`, medium |

Rules that can raise a PR above medium: `classify` adds `surface:ui` (floor medium, `BUILTIN`, `tags.py:45-46`) for a task with `ui: true`; `trusted_edits` (an edit to what the checks run) makes it critical; any `sev:` or tag label only raises (`tags.py:152-196`). `.github/tags.json` has no `owner_merges` key, so the owner merges only from critical (`tags.py:103`).

Review for medium (`FWX/docs/agent-guide.md` section 5 table, same as `FORGE/AGENTS.md`): one reviewer, another session and model than the author; passes with a valid review record at the head; "armed by fwx; GitHub merges". High needs a two-family council; critical is "never: pending owner merges". So an `orca/`-only PR is medium and no owner merge; a PR that also changes `lib/fwx/execute/**` (for example to add worker `started`/`model` to `listing_json`) is high; one that touches `.github/**` or `gate/**` is critical.

Checks: `FWX/.github/workflows/checks.yml` runs `tests/test_*.py` in 3 shards on ubuntu, a Windows/macOS portable job, and nothing for `orca/` (grep of `.github/workflows/*.yml` for `orca`/`panel` found no match). `FWX/.claude/fwx.json` `project.checks` is the same loop over `tests/test_*.py`; `ui: false`; `default_branch: master`; `default_branch_protected: true`. The plugin's own tests (`orca plugin test`) need the Orca app and are not in a repo check (could not look at a CI step that runs them: none exists in `checks.yml`).

## Which earlier work built or touched the Orca plugin

`git log -- orca` in `FWX/` (history carried from forge) has five commits:

| commit | date | what |
|---|---|---|
| `f9934c7` | 2026-11-15 | "WIP Orca plugin, a status bar chip and a Sesion panel": chip = project, profile slot, eight-cell bar; tooltip = roadmap on one line; `orca plugin test` 14 pass |
| `6330d83` | 2026-11-15 | chip reads `<project> · <phase> · <stage> · <bar>` and uses the `hammer` icon ("The owner wants the phase and the stage in it (D155)"; "no anvil" in Orca's fixed icon set) |
| `ac4ecca` | 2026-11-17 | plugin shows English, not Spanish |
| `85eb84b` | 2026-11-26 | `feat(fwx): render fwx wave run cleanly in Orca` (merged as forge PR 263, branch `feat/fwx-orca-workflow`): `fwx wave list --json` (`listing_json`), `parseWaves/activeRun/flowRows`, chip and tooltip show the live run, panel gets a "Workflow" section; one-card status mail; sender terminal in the phase worktree; Orca run objective `fwx <part> (<run>)` |
| `46043df` | 2026-11-26 | fixes of PR 263's adversarial review |

None of these has a phase folder in the repositories I can read: forge's `.apex/milestones/` holds only v2 phases 02, 04, 05, 06, 07, 08, 11, 20 (`git ls-files .fwx`). The decision ids "D155" and the 11-15 work come from a store older than this history. I found no tracked `context.md` of a phase that built the chip or the panel (searched forge git history for deleted `.apex/milestones/**/context.md`: only phase 11 appears; closed phases 03, 09, 10, 12-19 are not in the tree or in git history under `.apex/milestones`).

Related Orca-integration work that is not the plugin: ADR 0007 (wave agents run as Orca workers started by `fwx wave run`, 2026-11-25); phase v2/03 "UI walk on Orca", merged as PR 381 on 2026-12-09 ("the UI walk rebuilt on a pinned headless agent-browser 0.43.0": `walk.py`, `ui-walker.md`, `ui-verifier.md`; no `orca/` file); heal 16 (PRs fwx#11-#15, wave-run conversation/relay with the orchestrator, 2026-12-19).

## What was decided about Orca, panels and the look

Phase `v2/06-identity` (`FORGE/.apex/milestones/v2/phases/06-identity/context.md`): **"discuss paused, not frozen"**, no plan, nothing approved (`Approved UI: None yet`). Its 38 decisions (2026-11-26) that bear on this phase's three views, in force unless the file marks them superseded:
- D10: "The Orca right-sidebar panel is the one home of fwx in Orca"; owner: "sidepanel is goated". A chat-bar item only when Orca ships composer items (stablyai/orca PR 48817, open in the research, not installed).
- D11: remove the chip from the bottom status bar ("its not really readable and anticlimatic"). The chip is still in `FWX/orca/orca-plugin.json`.
- D12: "No waiting-for-you list": requests to the owner stay where they arise; the panel does not manage requests (the new phase's "Out: a question inbox" matches this).
- D13/D15/D25/D35: panel shows project status, the current milestone with each phase's status (overview of all at once, completed phases compact), the current phase's stage, each executing part as its own live component; "deep and data-dense at a glance".
- D17: project status includes master's CI and open PRs "not as a status line but as dynamic visual components".
- D24 (supersedes D16): no decisions view and no plan in the panel.
- D26: a running part shows "tasks, completion, and the agents spawned counted by type (executor, reviewer, UI walk, ...)"; no durations or timings; agents aggregated, not one row each.
- D23 (supersedes D20/D5): GUI, not terminal; shadcn/Linear restraint, black, white, greys, a little forge pink; none of the terminal idioms. D19: reference is the owner's board images. D34: bento grid on top. D37: clarity over flash, every datum with a short text label.
- D9/D18: prototypes are HTML from `forge/ui/tokens.json`, built with the full design stack; Approved UI pages live in `demo/settled/` per the context template.
- Phase 06's four panel rounds were all rejected (round 4: Claude's "truly horrible", Gemini's `demo/4/index.html` never shown). "Requirement" list for its next discuss includes heal history display and wave-run status messages.
- "From phase 09 (2026-12-09)": how fwx's agents look in Orca moved into 06; it "stands against ADR 0007".
- `FORGE/.apex/milestones/v2/milestone.md` v2 scope: "06 identity (fwx's look in Orca, after fwx works)"; order note 2026-12-10: "06 identity waits for the owner's inspiration".

ADRs that touch Orca or what the panel reads (`FORGE/.apex/adr/`): 0007 (Orca workers), 0027 ("`wave list` stays local (Orca's panel polls it) and no top-level `fwx status`"; `fwx pr status N` / `fwx pr wait N` is the one PR reader; rejected "PR columns in `wave list`"), 0008 (working documents in `.apex/` as Markdown and TSV; rejected "a database with a web panel"), 0025/0026 (merge by severity armed by fwx; a phase is reviewed once, at the close), 0013 (issues in Linear; `fwx` repo's issues go in project `forge` with label `fwx`), 0020 (Gemini 4 Neon). `FORGE/.apex/durable/philosophy.md:24`: "Orca first, other harnesses after." `durable/identity.md`: fwx "should feel stable and fast: the developer watches the work move in Orca and comes back to results"; "Not a replacement for Orca ... It uses their workers, browser, panels and subagents instead of rebuilding them."

Orca plugin limits already measured for 1.4.273 (`06-identity/research/orca-surfaces.md` sections 2-3): panels are right-sidebar tabs (max 64), left sidebar `sidebarCards` reserved and empty, width set by the user (default 350 px, min 220), HTML panels get `--orca-*` variables incl. `--orca-font-sans/-mono`, frame cannot read disk or network (all data through the worker), worker push `orca.panels.post` max 256 KiB and 200 per 10 s, panel pull `plugin.request` max 1 MiB; components panels have `Progress`, `Badge`, `Table`, `Tabs`, `Tree`, `KeyValue`; `orca plugin shot` takes PNGs for review; status bar text 64 chars, tooltip 256, no HTML. `panel-data.md` (same folder, 2026-11-26) lists the panel's data gaps then: the plugin worker has no `CLAUDE_CODE_SESSION_ID`, so `fwx session --json` returns `phase_dir: null` in the worker; `phase list` stage is `null` for a phase with no stage row; worker `started`/`model` dropped from `wave list --json`; no tokens or cost from fwx or Orca then (`wave cost` has since landed, phase 17).

## Where this phase sits among the others

**This phase** is `FWX/.apex/milestones/v1/phases/01-orca-sidebar/` in fwx's own repository: milestone v1 and phase 01 are brand new (templates, empty `audit.tsv`, `context.md` unfilled). The first milestone and phase of fwx as a repository of its own. It is not a phase of forge's `v2` milestone, and no `v2` file names it.

**Forge milestone v2** (`FORGE/.apex/milestones/v2/milestone.md`), goal "fwx as the owner's SOP". Order lines, latest last:
- 2026-12-10: 09 teams -> 14 one-package -> 04 proof in real use -> 05 fixes -> 02 simplify commands; 03 UI walk closed (PR 381); "06 identity waits for the owner's inspiration; 07 and 08 stay paused until the proof".
- 2026-12-13: 17 cost summary -> 18 review at close -> heal 09 -> 14 -> 04 -> 05 -> 02. 2026-12-14: 18 -> 19 (orchestrator commands) -> 14 -> 04 -> 05 -> 02. 2026-12-16: 14 is one phase with parts; team proof is not a requisite.
- 2026-12-19: "after phase 14 closes, 20 (GitHub issues instead of Linear) comes first, then a docs phase".

**Status of the neighbours** (merge evidence in `git log --first-parent`; their context files are not in the tree):
- 17 cost summary: merged around 2026-12-14 (merge commit `2dcf868d`, branch `fwx/v2-17-cost-summary`); product is `fwx wave cost` and `research/cost.json`.
- 18 review at close: PR 423, 2026-12-15 (ADR 0026). 19 orchestrator commands: PR 424, 2026-12-16 (ADR 0027).
- 09 teams: PR 398, 2026-12-12. 10 Windows compat: PR 364. 12 parcel tags: PRs 366-370. 13 fwx way of working: PR 385. 03: PR 381.
- 14 one-package: PRs 429, 437, 448, 449; last merge 2026-12-20. `FORGE` commit `bbead3c9` (2026-12-17, "WIP refactor(fwx): ... plugins/fwx and the engine code that read into it leave"): fwx moves out of forge into its own repository; PR 452 (2026-12-20) "fwx's documents are public in the engine's history".
- Still in `FORGE/.apex/milestones/v2/phases/`: 02 simplify-commands (not started; discuss next), 04 proof-in-real-use, 05 fixes-from-proof, 06 identity (discuss paused), 07 factory and 08 weekly-improvement (paused), 11 deferred-platform, 20 github-issues (seeded, `audit.tsv` stage null, "Surfaces: security", "Approved UI: none"). The docs phase after 20 has no folder yet (research in `FORGE/.apex/research/docs-audit.md` and `research/architecture/`).
- Forge's open work on 2026-12-21 is a batch of `fix/*` PRs (#487-#508), not a phase.

**Neighbours the theme touches without naming them:**
1. **Phase 06 identity** (above): owns D10-D38, the panel's look and what it shows; paused; nothing approved. The new phase's three views overlap D13/D15/D17/D25/D26. D11 (remove the chip) and D12 (no waiting list) are decisions this phase's description already echoes in its "Out". Whether 06 is superseded, resumed or reused by v1/01 is not written anywhere I read.
2. **Phase 17 cost summary**: `fwx wave cost --phase D --json` and `research/cost.json` are the source for "the phase's cost" in the second view. The guide says the Gemini seats are "counted and never priced", exit 77 when no Claude token could be read.
3. **Phase 18 / ADR 0026 review at close and the gate**: the third view's "review gate" is the `Review gate` status the gate posts as `<severity> [<tags>]: <what passed or is owed>` (`FORGE/AGENTS.md` Review gate paragraph; guide section 5) and `fwx pr status N`, written up in phase 19/ADR 0027. `wave close` posts the record, labels and arms the PR.
4. **Phase 19 / ADR 0027**: says `wave list` stays local because "Orca's panel polls it"; no `fwx status`; PR columns in `wave list` rejected.
5. **Phase 03 UI walk** (PR 381): the UI walk is a stage after executing (`stages.json`: `... executing -> reviewing -> ui-walk -> phase-review -> closed`); D26 lists "UI walk" as an agent type to count. A UI phase also carries the `surface:ui` tag (medium floor) and an `Approved UI` section pointing at `demo/settled/` pages, which `context.md`'s template asks for.
6. **Phase 14 one-package and the move of fwx to its own repository**: this phase lands in the repository that `forge plugin add danitrrga/fwx` installs; `FWX/forge-plugin.json` (`area:gate`, critical) is the manifest forge reads. The gate's provider is fwx's repository.
7. **Phase 20 GitHub issues**: the second view's "roadmap" and any issue count (D17 mentioned Linear open issues in `fwx project state --json`) depend on Linear today (ADR 0013); phase 20 plans to replace it.
8. **Phase 07 factory, 08 weekly improvement**: paused; the factory's job states (`claimed ... done failed needs-owner`) are separate from phases and `phase list` does not list them (`panel-data.md`). The new phase's "Out" already names the factory.
9. **Heal 16** (fwx PRs #11-#15, 2026-12-19): changed `fwx wave run`'s conversation and relay with the orchestrator chat (`fwx wave run --orchestrator`, replies relayed); the "question inbox" the new phase leaves out is the area this heal touched.
10. **Docs phase** after 20: `FORGE/.apex/research/docs-audit.md:52,104` notes Orca has "no link or definition in either repo" and is listed as a prerequisite only in some places.

## Files read

`FWX/.apex/milestones/v1/phases/01-orca-sidebar/context.md`, `audit.tsv`; `FWX/.apex/milestones/v1/milestone.md`; `FWX/.apex/project.md`; `FWX/AGENTS.md`; `FWX/README.md`; `FWX/.github/tags.json`; `FWX/.github/workflows/checks.yml` (first 80 lines); `FWX/.claude/fwx.json`; `FWX/forge-plugin.json`; `FWX/orca/orca-plugin.json`, `orca/src/worker.ts`, `orca/src/session.ts` (lines 40-100); `FWX/lib/fwx/core/tags.py` (lines 1-52, 100-200); `FWX/lib/fwx/execute/run.py` (lines 283-330); `FWX/docs/agent-guide.md` (grep for orca/cost/trusted/surface; lines 360-380, 473-480, 608-640); `FWX/lib/fwx/routes.py` (grep); `FORGE/.apex/milestones/v2/milestone.md`; `FORGE/.apex/project.md`; `FORGE/AGENTS.md`; `FORGE/.apex/adr/0007, 0008, 0013, 0026, 0027` (and a list of all ADR names); `FORGE/.apex/durable/identity.md`, grep of `philosophy.md`, `value.md`, `command-guard-design.md`; `FORGE/.apex/milestones/v2/phases/06-identity/context.md`, `research/orca-surfaces.md` (sections 2-3 and Unproven), `research/panel-data.md`, head of `research/orca-chat-chip.md`; `FORGE/.apex/milestones/v2/phases/20-github-issues/context.md`; head of `02-simplify-commands/context.md`; head of `FORGE/.apex/research/web-pages-inspo.md`; git logs of both repositories.

## Limits

- Inputs to the Orca plugin: the three fwx commands above and Orca's plugin host (`workspace.readContext`, `workspace.list`, `statusBar.update`, `panels.post`). Output: a chip and one panel. The plugin holds no write capability (`workspace:read` only).
- Anything that adds a data field to `fwx wave list --json` is in `lib/fwx/execute/run.py` (high); a new `fwx` command goes in `lib/fwx/routes.py` (medium) with a `### fwx <object>` guide section (`AGENTS.md` rule 3, enforced by `tests/test_agent_guide.py`).
- A change to `.github/**`, `gate/**` or `forge-plugin.json` is critical and waits for the owner.
- `AGENTS.md` rule 4: "Only commands write `.apex/`"; rule 7: tests build a toy world with `tests/helpers.py` and read neither the real home nor real configuration (the plugin's own tests are `orca plugin test`, outside `tests/`).

## Unproven

- Could not look at: any context.md, plan or ADR of the phase(s) that created the chip and panel in November 2026 (the "D155" decision, the PR 263 phase): no such file in either repository's tree or `.fwx` history; closed phases 03, 09, 10, 12-19 have no folder in forge's `.apex/milestones/`. Their content is known here only from commit messages and merge commits.
- Could not look at the private store (forge's `.forge-data.git`): `git --git-dir=.forge-data.git` reports "not a repository" at `FORGE/`, so any private `docs/` or `.apex/` file outside what `git ls-files .fwx` lists was not read.
- Could not look at the plugin running: Orca was not driven; `orca plugin test` and `orca plugin check` were not run; no screenshot of the panel.
- Phase 17's actual scope and its `context.md` were not read (not in tree); `fwx wave cost`'s fields were read only from the guide paragraph and `routes.py:75`, not from `execute/cost.py`.
- The severity table comes from running `path_tags`/`classify` with `.github/tags.json` at the working tree, not from the base branch of a PR or the live gate; the gate's own record for a past `orca/` PR was not looked up.
- Whether forge's `v2/06-identity` decisions carry over to fwx's `v1/01` is not stated anywhere I read.
- Phase numbers 17-19 and the PRs come from `git log` subjects and merge commits, not from a phase list command (no `fwx phase list` was run).
