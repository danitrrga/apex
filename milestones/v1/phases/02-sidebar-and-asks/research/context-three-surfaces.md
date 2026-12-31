# The three surfaces of issue 105 today, and what Orca allows

Read 2026-12-31. Extraction only. `A:` is the Apex repository, `P:` the Plasma repository (the one that holds it under `plugins/apex`). Orca installed: 1.4.316. The earlier Orca notes (`P:.apex/milestones/v2/phases/06-identity/research/orca-surfaces.md`, `orca-chat-chip.md`) measured 1.4.273 and 1.4.261.

## Components

| Part | What it is |
|---|---|
| `A:lib/apex/execute/run.py` | The run. `tell` (524-531) sends one message to the orchestrator's chat, `announce` (537-550) sends one once per key, `steer` (552-617) forwards questions, `relay` (619-698) gives the reply back. |
| `A:lib/apex/execute/close.py` | `close` (240-263) sends the one end mail of a close. |
| `A:lib/apex/execute/orca.py` | `send_status` (331-335) is `orchestration send --from <run terminal> --to orca_session_id:<uuid> --type status --subject S --body-file F`. |
| `A:lib/apex/execute/relaunch.py` | Moves a run into its own terminal; the chat gets only the background command's last line and exit code (1-12). |
| `A:skills/execute/references/executing.md`, `closing.md` | Tell the orchestrator how to read and answer. |
| `A:lib/apex/state.py`, `commands/state.py`, `commands/panel.py` | Heal folders, `apex phase list`, the sidebar's JSON. |
| `A:agents/demo.md`, plugin `design` (`scripts/design.py`, `verdict/`, installed outside both repositories) | Decision pages. |
| `P:hooks/consent_guard.py`, `P:scripts/consent/omarchy`, `P:plasma/hooks.py` | The consent window. |
| `A:orca/src/worker.ts`, `A:orca-ui/src/` | The Apex sidebar plugin (`apex-session` 0.2.0, needs Orca `>=1.4.291`, `A:orca/orca-plugin.json`). |

## Flow

### 1. Messages of a run in the orchestrator's chat

**Setup.** The orchestrator starts `apex wave run` / `apex wave close` with `--orchestrator "orca_session_id:$ORCA_AGENT_SESSION_ID"` (`A:skills/execute/references/executing.md:8`, `closing.md` step 1b). Without the flag nothing is sent (`run.py:541`, `554-555`). Each body is kept in `<run folder>/told/<n>.md` (`run.py:526-530`); the subject is not saved there.

**Every message sent to the chat.** `<part>` is the part folder's name, `<D>` the Orca dispatch id.

| Kind | When | Subject | Body | Who must act |
|---|---|---|---|---|
| Worker question or escalation | each poll tick, per unread `question`/`escalation` in the run's inbox not yet forwarded (`run.py:557-616`) | `[<part> <unit> dispatch:<D>] <the worker's subject or body, first 160 chars>` (`run.py:570-571`) | template below (`593-594`) | the orchestrator replies; the owner only for taste or direction. The worker waits, at most 3 x its role's limit (`run.py:1095-1098`) |
| Orca's own escalation (error, usage limit, quiet tool, failed start) | same tick, when the payload carries more than `taskId`/`dispatchId` (`run.py:574`) | same form | Orca's text only; "no reply cures it, so none is asked for or waited on" (`run.py:574-592`). A usage-limited non-Claude review seat is also stopped and falls back (`576-589`) | informs; Orca's text itself proposes commands; `executing.md` speaks only of questions and blockers |
| Answer cannot be relayed | Orca returned no id for the forwarding message (`run.py:602-605`) | `[<who>] answer cannot be relayed` | "Orca named no id for the message that forwarded this <type>, so the run cannot match a reply to it and the worker of <who> will not get one through the run. It waits until its question limit." | informs |
| Answer not given | Orca refused the run's relayed reply (`run.py:685-689`) | `[<unit> dispatch:<D>] answer not given` | "Orca refused the run's reply that carries your answer to the worker of <who> (<why>). The worker still waits on its question until its limit; the answer is kept for its next attempt." | informs |
| Stall | a worker quiet for 15 min (`STALL_S`, `run.py:119`), once per dispatch (`1105-1114`) | `[<part> <unit> dispatch:<D>] no activity for <n> min` | see example; names `worker-read` and `worker-stop` | informs; "is not stopped; its limit still runs" |
| Wave CI not cured | the fixer of a red wave CI ended with no fix (`run.py:1420-1428`) | `[<part> <unit>] wave <n> CI not cured` | "The fixer of wave <n>'s red CI (<jobs>) ended with no fix (<how>). No round was spent and the run goes on; the final gate decides. In its words: <reason>" | informs |
| End of a run | `finish`, before the run's terminal closes (`run.py:1824-1829`) | `[<part>] run <run> <done\|failed\|needs-owner>` | `<why>` + blank line + `Details: apex wave --run <run> --json` | the orchestrator acts by `executing.md:9-11`; `failed` and some `needs-owner` reach the owner |
| End of a close | `close`, exit 0, 1 or 3 only, from the close's own terminal (`close.py:249-262`) | `[<phase>] close <done\|failed\|needs-owner>` | the close's last line: `close <phase> <status>: <step lines joined by "; ">` (`close.py:235-237`) | the orchestrator acts by the exit table of `closing.md`; on 1 or 3 it tells the owner |

Not sent:
- An end-of-run mail for a close run (`run.py:1824`).
- An end-of-run mail for a **fenced** run (paused, interrupted, Orca not answering): `run.py:1778-1783` does not call `finish`.
- A close mail on exit 2 (`close.py:249`).
- A mail when a wave merges (`run.py:64`, module text; commit `e71bd8b4` removed it).
- A routine `worker_done` (`executing.md:8`).

An `announce` message that Orca refuses is dropped (`run.py:545-548`). Workers also get one note, not the chat: `Wave <n> CI is red` (`run.py:1447-1449`).

**The forwarded question's template** (`run.py:593-594`):

```
The <question|escalation> of a worker of run <run> (<part> <unit> dispatch:<D>):

<subject and body>

Answer it with a reply to this message, your answer on stdin. The run gives it to the worker, which carries on in its worktree:

    orca orchestration reply --id <the id of this message> --body-file -
```

**How the skill says to answer** (`executing.md:8`): "That mail is what wakes you: put no Monitor on the run's output or its terminal. Answer it with a reply to that message, the answer on stdin"; "Workers never address the owner: he talks only to you, and you relay to him only what is his (taste, direction) and answer the rest yourself."

The run writes the reply to `told/answer-<message id>.md` (`run.py:665-668`), gives it to the worker (676) and keeps it for the unit's later attempts (696-697). A second reply, or one on no forwarded question, is noted and not given (648-661).

**Other lines the chat receives (not mail).**
- The background command's last line: `run <R> <done|failed|needs-owner>: <why>` (`run.py:1798`).
- `apex wave run: ...` refusals and "the run's terminal was closed or its process ended" (`relaunch.py:57`, `191`, `206-219`).
- After a close, `apex pr wait`'s line (section 3b).

**Real examples** (bodies from `P:.git/apex/runs/*/told/`; subjects are not on disk):

- Question (cut): "T1 of 25-bench-and-tools-say-it-once: two questions before I do plan items 2-6 and pony-14 [...] Q1: may I also write tests/test_skill_bench.py, [...]? None is in my file list. Option A (I recommend it): yes. [...]"
- The reply to it (cut): "Q1: A. You may write tests/test_skill_bench.py, [...]. Lower the baseline only for sites the change removes. One case for each repaired fault, no more."
- Orca escalation (cut): "Worker stopped on an error without reporting / Worker structworker_<id> hit an error while running task \"<part> T1 (executor)\" (task_<id>). Error: API Error: Can't reach the API server [...] The Dispatch is still open. Answer it with your Orca CLI's `orchestration send --to dispatch:ctx_<id> ...`, retry it, or stop the worker."
- Orca escalation: "Worker tool has gone quiet / [...] has shown no tool output from Bash on task \"33-plugins-answer-right T1 (executor)\" [...] for 111 min. It is still running; nothing was stopped."
- Stall: "Worker r1 of run 09.6-docs-branch-0ff31e6-1 shows no activity for 15 min (Orca's `lastActivity`) and is not stopped; its limit still runs. / Look at it: orca orchestration worker-read --dispatch ctx_<id> / Stop it if it is stuck (the run then judges its last line): orca orchestration worker-stop --dispatch ctx_<id>"
- Answer not given: "Orca refused the run's reply that carries your answer to the worker of T2 dispatch:ctx_<id> (orca orchestration reply failed (exit 1): invalid_argument: --retry-request must be the UUID Orca reported [...]). The worker still waits on its question until its limit; the answer is kept for its next attempt."
- End, done: "the gate passed on c4523aa6 / Details: apex wave --run 25-bench-and-tools-say-it-once-05b39f2-1 --json"
- End, failed: "T1 ran past its limit of 5400 s and was stopped / Details: apex wave --run 32-servers-answer-right-ffd3709-1 --json"
- End, owner decides (older run): "the diff edits what the checks take as good, so the owner decides: The pull request edits CI workflows (.github/workflows/review-gate.yml). / Details: fwx wave --run <run> --json"
- Close (`P:.git/apex/close-end-mail.md`, the last close only; local path replaced): "close 21-user-settings-go-again done: Parcel: critical [area:core, area:hooks, area:keystone, area:protected]: hooks/sensitive_files.py is area:hooks; record: closing review run <run>: fresh seats over ffd37099..fb6c7939; record: valid, written to <checkout>/.apex/[...]/close-record.json; post: SKIP (no --pr); labels: SKIP (no --pr)"

No example was found of "answer cannot be relayed" or "wave CI not cured". Plasma's run states hold 11 forwarded questions with a `relay` entry, 5 of them answered through it; the latest such state file is dated 2026-12-29.

### 2. History of the heals

**Where a record lives.** `.apex/milestones/<vN>/heal/NN-slug/` with `plan.md` and `status.md`, made by `apex heal new` (`A:lib/apex/state.py:842-857`; the only `heal` verb in `A:lib/apex/routes.py`).
- `plan.md` has Purpose, Extent (In/Out) and Growth (`A:templates/heal/`).
- `status.md` has the title, then `Now`, `Done`, `Blocked`.
- Closing writes `Closed: YYYY-MM-DD` directly under the title (`A:skills/heal/SKILL.md:17`).
- Some heals add `research/` or `report.md`. `P:` heal `07-simplify-past-work` has parts (subfolders with `context.md`, `plan.md`, `audit.tsv`) and at its top `audit.tsv`, `context.md`, `premortem.md`, `report.md`.

**Count.** 16 heal folders.

| Repository | Heals | State |
|---|---|---|
| `P:.apex` | 9, all in v2 (01-engine-backlog to 09-apex-for-bots) | 8 closed (all 2026-12-29), 1 open (08-sensitive-files) |
| `A:.apex` | 7: 3 in v1, 4 in v2 | all closed (2026-12-22 to 2026-12-29) |

Only `P:` 07 has an `audit.tsv` at its top.

**What commands give.**

| Command | What it says about a heal |
|---|---|
| `apex phase list` | one line `vN/heal/NN-slug  open\|closed` (`A:lib/apex/commands/state.py:153-154`) |
| `apex phase list --json` | `milestones[].heals[]`: `name`, `dir`, `open` (`state.py:143`). No title, date or summary |
| `apex audit <dir>` | rows only where an `audit.tsv` exists; else "audit.tsv does not exist" |
| `apex wave cost --phase <heal folder>` | works where the heal had wave runs: `P:` 07 printed "cost: total $167.59 (Claude API list price...), wall 55h55m" and per-role, per-run lines; its part 14 printed $6.38. Both printed the same orchestrator ($1.33, 13 calls) and subagent ($1.97) lines. `P:` 09: "apex wave cost: no run of ..." (exit 2) |
| `apex panel` | nothing. The roadmap walks phases only (`A:lib/apex/commands/panel.py:97-106`); a heal branch `apex/vN-heal-...` does not match `_PHASE_BRANCH` (`panel.py:32`); a heal part's worker branch is dropped, "a heal's part is in no phase" (`panel.py:71-73`). The JSON printed from the Apex checkout contains no "heal"; a grep of `orca/` and `orca-ui/src` for "heal" matched nothing |
| `recap` skill | reads each open heal's `status.md` as prose (`A:skills/recap/SKILL.md`, step 3) |

**Machine-readable today, per heal:**
- Number and slug (folder name), milestone, open or closed (the regex at `A:lib/apex/state.py:50`, `217-220`).
- The close date is in the matched line, but no command prints it.
- Price only where wave runs exist, from run state in `.git/apex/runs/` on the machine that ran them (not committed, `run.py:80-81`, module text). On this machine 52 of the run states in `P:` belong to heal 07 and no other heal has one; `A:`'s 5 run states hold none.

**Prose only:** title (there is only the slug), purpose, what was fixed, pull request numbers and merges (written in varying forms in `status.md`), blocked and turned-down items. No opening date is in the templates; git history of the documents branch has when the folder was added.

### 3. Where a person is asked to decide

#### 3a. Decision and verdict pages

1. `apex discuss --json` hands the orchestrator `verdict_tool` (config `paths.verdict`) and `verdict_command` (`project.verdict_command`) (`A:lib/apex/commands/discuss.py:64-65`).
2. The orchestrator launches `demo`, which writes 2 to 5 self-contained HTML variants and `decisions.json` into the phase's `demo/<n>/` (`A:agents/demo.md`, steps 3-4).
3. `python3 <verdict_tool> verdict <dir> --no-open` builds `index.html` (`design:scripts/design.py:216`, which runs `verdict/verdict.mjs`).
4. The orchestrator opens it "the way the user's instructions say", says it is ready and ends the turn, naming the page (`A:skills/discuss/SKILL.md:27`).
5. The person sees items: options with figures, tables with keep/trim/drop, approve rows, rank, number, pin, free notes (`design:verdict/README.md`).
6. The answer comes back by hand: he presses `Copy answers` and pastes JSON into the chat. No server, nothing waits, nothing is sent from the page; picks are kept in the browser's `localStorage` (`verdict/README.md`; `verdict/client.js:278`, `335-336`).
7. The pick goes to `## Approved UI`; a screen is then settled into one live page `demo/settled/<name>.html` from `A:templates/settled-page.html`; "A pick is never closed in chat" (`SKILL.md:29`). A small logo or animation is shown in the chat with `::orca-visual` (`SKILL.md:29`).
8. The UI walk builds a review page the same way (keep / redo / not a defect), else numbered items in the chat (`A:skills/execute/references/ui-walk.md:16-17`).

#### 3b. Questions and stops in the chat

| Stop | What the person gets | Source |
|---|---|---|
| Discuss rounds | a check of up to three lines, then `**Q1** - title`, lettered options each with what it implies; he answers in one line `1 b; 2 a (a note)`; questions only in the orchestrator's own message | `A:skills/discuss/references/rounds.md:10-21, 35` |
| General rule | numbered questions, only taste or direction; the rest decided and listed as assumptions | `A:playbooks/orchestrating.md:9` |
| Size of a topic | one question with up to six options and a recommendation | `A:skills/wayfinder/SKILL.md:25, 40` |
| Before `premortem` | refusal in plain words when a UI screen has no settled page | `A:skills/premortem/SKILL.md:38-40` |
| Stop after `premortem` | one hard-stop message: playback; final check (numbered); objections (numbered); what he must do first; the plan opened. He then asks `execute`, a replan, or says the intent was misread | `A:skills/premortem/references/stop.md:4-14` |
| Back to the discuss | one line with the reason, needs his yes | `orchestrating.md:11` |
| Review of a part | the report pasted whole (`A:templates/phase/report.md`: Parcel, Goal, Done, Assumptions, Outside, Evidence, PR; at most about 40 lines). Blocks when a task is `ui: true` or `review: blocking`, with 1 good / 2 implementation problem / 3 intention misread; else he replies when he likes | `A:skills/execute/references/phase-review.md:13-16`; `part-report.md` |
| Run `failed` / `needs-owner` | what was tried, or a numbered question | `executing.md:9-11`; `needs-owner` causes at `run.py:520-521, 601, 1049, 1161, 1350, 1533, 1608, 1699, 1703`, fences at `1164, 1189` |
| Finished pull request | the body is the report template (`closing.md` d). The close prints `Parcel: ...` and `merge: armed: #N ...` or `not armed: owner merges ...` (`A:lib/apex/core/arm.py:133-155`). `apex pr wait` prints `PR #N <state>; checks x/y; Review gate <state>: <text>; auto-merge on; head <sha> -> <outcome>`, exit 3 "the owner's move", and keeps a status comment on the PR (`A:lib/apex/commands/pr.py:1-45`). On anything but `merged:`, "tell him the line: the move is his" (`closing.md` e) | as named |
| Critical PR, `review` label | only the owner merges | `arm.py:132-137`; `A:gate/review_gate.py:23` |
| Heal | what is broken, the name (his yes), growth, close (his agreement) | `A:skills/heal/SKILL.md:11-17` |
| Others | `setup-documents`: one short question per message, writes nothing without a yes (`:12`, `:57`). `catch-up`: nothing closed or removed before his yes. A private finding with no check or no private repository: tell him (`A:skills/execute/SKILL.md`, Issues). A skill-proposer patch only if accepted (`phase-review.md:12, 15`). `phase ... --take` only when he asks | as named |

**Outside the chat today:** the sidebar's PR view has `Arm` and `Merge` buttons (a second press confirms; `merge (admin)` where the gate holds the PR), plus `Re-check` and `Open` (`A:orca-ui/src/PrsView.tsx:25-66`, `A:orca/src/worker.ts:184-196`).

A grep of `skills/`, `agents/` and `lib/` for `AskUserQuestion`, `gate-create` and `gate-resolve` found one hit, which removes `AskUserQuestion` from workers (`lib/apex/execute/orca.py:51`).

#### 3c. Plasma's consent window

| Question | Answer | Source |
|---|---|---|
| What | a `PreToolUse` row `guard_tool_use.py --consent`, matcher `Bash\|mcp__.*`, timeout 300 s, `onFailure: block`, Claude Code only; the rules live in `consent_guard.py` | `P:plasma/hooks.py:85-96, 126-129`; `P:hooks/consent_guard.py:1-11` |
| Switch | `integrations.consent` in `config/plasma.json`, rules in the stack's `config/gateway.json`, each project's `production: {branches, commands}`; then `plasma sync --apply --all` | `P:plasma/lib.py:45-55`; `P:examples/gateway.json`; `consent_guard.py:487-500` |
| Which system | Linux only: `LINUX_ONLY_INTEGRATIONS = ("consent",)` | `P:plasma/lib.py:52-55, 130-133` |
| Windows, macOS | the row is not written, so this window asks nothing; `plasma doctor` shows SKIP "consent is Linux-only for now". Checked on Windows: the user settings hold no `--consent` entry | `lib.py:52-55`; `P:plasma/cli.py:1076-1079`; `P:docs/agent-guide.md:519-522` |
| When it opens | a `git push` to a listed production branch, a command starting with a listed production command, or a named MCP tool. Known ways past are listed in the code (git alias, a script that pushes, `push` behind a variable) | `consent_guard.py:642-653, 1115-1201` |
| No person there | `PLASMA_CONSENT=unattended` blocks with no window | `consent_guard.py:1335` |
| What it shows | a floating terminal: "Consent: <project>", What, the exact command, Changes, Risks, "Asked in <cwd>; the answer is No after N s.", then `gum confirm` "Run it?" defaulting to No | `P:scripts/consent/omarchy:130-158` |
| Needs | `WAYLAND_DISPLAY`, `gum`, `omarchy-launch-floating-terminal-with-presentation`, `XDG_RUNTIME_DIR`; the adapter must lie in `scripts/consent/` (`omarchy` is the one named) | `omarchy:46-55`; `consent_guard.py:526-539` |
| Outcome | exit 0 approves; 1 declined, 4 timeout, anything else error; all three deny with "Do not retry it or work around it"; one line in `~/.plasma/state/consent.log` | `consent_guard.py:1250-1370` |

`closing.md` says "A deploy goes only through the consent window; a \"no\" is reported once, not retried."

#### Other stops for a person found in Plasma

| Stop | Source |
|---|---|
| `plasma init` asks `<tool> found: manage its config too? [Y/n]` | `P:plasma/cli.py:2660-2700` |
| `plasma config` asks `write these changes? [y/N]`; a profile name may be typed | `P:plasma/configure.py:862-864, 983` |
| `plasma new`: selector questions, then `make it? [y/N]` | `P:plasma/ask.py:40-50`; `P:plasma/new.py:217` |
| Refusing hooks (command guard, sensitive files, worktree guard): no window, the call is denied; the command guard's texts say to ask the user or have him run it | `P:hooks/guard_tool_use.py:609, 826`; `sensitive_files.py:361`; `worktree_guard.py:398-400` |
| `plasma secrets off` lifts the sensitive-files hook; a person's toggle | `P:plasma/cli.py:1247-1255` |
| Project `permissions` `allow`/`deny`/`ask` written into settings, so the harness's own permission prompt | `P:plasma/lib.py:390`; `P:plasma/skills.py:616-632` |
| Codex hooks approved with `/hooks` in Codex | `P:plasma/cli.py:1214` |
| cache-tax plugin: before a cold send of 50,000 tokens or more, the engine's dialog `Send anyway ($x)` / `Don't send` | `P:plugins/cache-tax/hooks/register.ts:17, 28-30, 207-215, 900-912` |
| Orca plugin install or enable of code needs `--approve` (the owner's) | `orca plugin --help` |

### 4. What Orca 1.4.316 allows

"Proven" means seen here in this Orca's CLI output or installed code. "Documented" means help, bundled reference, release note or PR text, not tried. The latest release is v1.4.328 (2026-12-30), not installed.

| Wish | Today on 1.4.316 | Evidence |
|---|---|---|
| Style a message card in a chat | **No.** `orchestration send` takes `--subject`, `--body`/`--body-file`, `--type`, `--priority`, `--payload`; no icon, colour or layout flag. Orca draws the card itself, heading "Message from" / "Task from" / "Update from" by sender role, several folded as "{{count}} messages" and "{{subject}}, and {{more}} more". No plugin contribution point names chat messages. The request for a plugin's name and icon on its mail, issue 43424, is open | proven: help, renderer strings, `plugin-contribution-points.js`. No card looked at on screen. Whether markdown or `::orca-visual` renders inside mail: not checked |
| Place something in the composer | **No.** `composerItems` occurs 0 times in `app.asar` and in the contribution points. The points are panels, commands, events, hooks, languagePacks, keybindings, vmRecipes, themes, terminalThemes, iconThemes, fonts, syntaxes, customEditors, newFiles, settings, statusBarItems, mcpServers | proven |
| Upstream PR 48817, `feat(plugins): add native chat composer items` | OPEN, not draft, `mergedAt` null, no review decision, last commit 2026-12-30T09:49:53Z, reviews by bots only. Adds `contributes.composerItems` (toolbar and footer; a click runs a command or opens a popover; an optional `resolve` command gets `{itemId, sessionId, agent, runtime, model}`; no worker push). Says "Fixes #62087", related #44069; both open. Not named in release notes through v1.4.328 (keyword filter) | proven: `gh pr view`; contents documented (PR body) |
| Inline visual that updates | **No update mechanism found.** One complete HTML file per visual, "with a new file name each time", under 512 KB, at most 8 per reply, scripts run, no network requests; it is shown by a `::orca-visual` line in the agent's reply. Theme tokens update live; named images are "read each time the page is shown". Since 1.4.273: local images by path (1.4.292), the scratch folder given to visuals (1.4.305), rounded cards (1.4.315) | documented: the installed `orca-chat-visuals` SKILL.md and release notes. Whether the HTML is re-read when shown again: not proven |
| Open a page beside the chat | **Yes, several ways.** (a) Plugin panel in the right sidebar: `orca plugin open <key> --panel <id>`, which does not take focus; `whenHidden: "keep"` (since 1.4.291) keeps an HTML panel running; Apex uses both. (b) Custom editor: `orca plugin open <key> --editor <file>`, or the plugin method `editor.open`. (c) `orca file open <path>`: a tab, the view stays put. (d) `orca tab create --url <url> --split right\|left\|down\|up`: "The tab opens behind the visible one; --focus shows it". The plugin host method list has none that opens a browser URL. "Open files beside a focused agent chat or room" is 1.4.317, not installed | help and reference (documented); (a) is in use by the Apex plugin (`A:orca/src/run.ts`, `openPanel`). `--split` not tried |
| Focus one chat among several | **No command or plugin method found for a project chat.** `chat` has only `rename`; `terminal switch` is for terminal tabs; `bot chats open` for a bot's chats; `worktree activate` opens a workspace. `agent list` gives every chat and terminal with its `orca_session_id` and state (`working, blocked, waiting, done`); `agent show` says where it is, with no focus; `agent send` types into a chat. Plugin: `terminal.focus`, `workspace.open`. Apex's sidebar does `terminal.focus` on the worktree's terminal, else `workspace.open` (`A:orca/src/worker.ts:171-182`) | proven: help and `agent-context`; host methods from this Orca's `host-api` reference |
| Plugin sees native chats | `agents.list` is described as agents with "their terminal"; issue 37615, "Let plugins see native chat sessions", is still open | documented, not measured |
| Status bar and panels | host API still 1.10; status bar items can align left or right (1.4.300) | documented: reference |

**A conflict to note on waking.** Apex says a `status` send wakes the chat (`A:lib/apex/execute/orca.py:331-332`; `executing.md:8`). `orca orchestration send --help` on 1.4.316 says "Status never wakes: put where your work stands on your item (bot) or task (worker) [...] to make one act, or to pass on your owner's decision or an instruction, send a question or handoff", and "An active worker's --type status (the default) to its own coordinator is recorded there too and wakes no one". The run sends from a terminal to an `orca_session_id:` chat; which rule applies to that case was not tested.

## Files read

- The phase's `context.md` (the empty template first, then the filled one).
- `A:lib/apex/execute/{run,relaunch,close,orca}.py` (run.py 380-1848; orca.py 1-70, 290-370); `lib/apex/commands/{panel,discuss,pr}.py`; `lib/apex/{routes,state,config,plan_step}.py` and `execute/cost.py` (in parts).
- `A:skills/{execute,discuss,premortem,heal,wayfinder,recap,catch-up}/` texts; `setup-documents` and `gather-context` (grep); `playbooks/orchestrating.md`; `agents/demo.md`; `templates/{heal,phase/report.md,settled-page.html}`; `permissions.json`, `plasma-plugin.json`; `orca/{orca-plugin.json,src/worker.ts,src/run.ts}`; `orca-ui/src/PrsView.tsx` (grep).
- `P:hooks/consent_guard.py`, `P:scripts/consent/omarchy`, `P:examples/gateway.json`, `P:plasma/{lib,hooks,cli,configure,ask,new}.py` (in parts), `P:docs/agent-guide.md` (grep), `P:plugins/cache-tax/{README.md,hooks/register.ts,hooks/hooks.json}`.
- Run folders `P:.git/apex/runs/` and `A:.git/apex/runs/` (`told/`, `state.json`), `P:.git/apex/close-end-mail.md`.
- Heal folders of both `.apex` (every `status.md` scanned; several read in full or in part).
- Plugin `design`: `verdict/README.md`; `scripts/design.py` and `verdict/client.js` (grep).
- `P:.apex/milestones/v2/phases/06-identity/research/{orca-surfaces,orca-chat-chip}.md`.
- Orca 1.4.316: `--version`, `status`, `--help`; help of `plugin`, `orchestration`, `chat`, `agent`, `bot chats`, `orchestration send`, `plugin open`, `file open`, `tab create`, `terminal switch`, `worktree activate`; `agent-context`, `plugin list`, `skills get orca-plugin-authoring` (manifest and host-api references), `skills get orchestration` (grep); installed `resources/` (`plugin-contribution-points.js`, `orca-chat-visuals/SKILL.md`, renderer greps).
- GitHub `stablyai/orca` through `gh`: PR 48817; PRs 57067, 82804, 88117 (summaries); issues 29155, 37615, 43424, 44069, 62087 (state); releases v1.4.274 to v1.4.328 (filtered).

## Limits

- The messages reach the chat through Orca mail; how the card looks is Orca's. Their inputs are the workers' mail, Orca's escalations and the run's result.
- Heals share the milestone folders with phases, but `apex panel` and the roadmap know phases only.
- Verdict pages belong to the `design` plugin (another repository's files); Apex only calls `verdict_tool`.
- The consent window and the cache-tax dialog are Plasma's, outside Apex's sidebar data.

## Unproven

- No tab was opened, no message sent, no screen moved. Could not look at any message card, visual, panel, verdict page or consent window on screen.
- Whether a `status` message wakes a chat on 1.4.316 (conflict above).
- Message subjects are taken from the code; `told/` keeps bodies only. Two kinds have no real example (section 1).
- PR 48817's diff was not re-read at its current head; its minimum Orca version there is unknown (the 1.4.273 note said `>=1.4.276`).
- Release notes were read through keyword filters; a change worded otherwise would be missed.
- Whether a visual's HTML is re-read on re-show; whether `tab create --split` puts a page beside a chat tab; whether `agents.list` or `terminal.focus` reach a native chat; whether Apex's workers open as chats or terminals on this setup.
- The consent window was not run (Linux only). No `design` page was built.
- Heals were counted in the two checkouts' `.apex` folders only; the documents branch on the remote was not fetched.
- Could not look at the price of any Apex heal: no run folder of one is on this machine.
- The identical orchestrator cost line for heal 07 and its part 14 was seen and not traced.
