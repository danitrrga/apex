# Final report: the heal `04-simpler-code` of Apex, 28 and 29 December 2026

## In short
- 36 pull requests, all merged. Seven areas read by three blind reviewers each, every finding checked by a fourth agent before anything was built.
- The engine (`lib/`, `bin/`, `gate/`) went from 18,270 to 17,675 lines: 595 lines fewer, while 218 commits repaired something in it (the repairs the reviews asked for are among them). The tests grew by about 2,315 lines, nearly all of them for faults that had no test.
- It is faster where a person or an agent waits:

| | before | after |
|---|---|---|
| CI of a pull request | 7 min 24 s | 3 min 48 s |
| programs started by `apex session --json` / `wave list` | 24 / 17 | 8 / 3 |
| `apex discuss --json` | 1.06 s | 0.52 s |
| git starts when a run starts again from its gate | 77 | 17 |
| git starts for the review of a critical part | 49 | 23 |
| programs started by `--facts` beside 40 runs | 49 | 9 |
| `test_plan.py` / the team test, on Windows | 85 s / 52 s | 10 s / 16 s |
| questions to Orca beside a run | up to 1,800 program starts an hour fewer | |

- "Less code" was reached less than hoped: about 2,870 lines were deleted and 2,270 written, most of them for repairs.

## Per area
Found = the findings of the three reviewers (code, security, what need not exist). The three numbers behind it count the points after findings of the same fault were joined: confirmed / worth considering / wrong or only noted.

1. **A run of agents.** 40 found; 21 / 14 / 1. Built: 89, 90, 93, 96, 97, 100, 104, 125, 131. An Orca that is gone pauses a run in place of ending it; only the orchestrator's address answers a worker; the undo command and the factory's way to run are out. Wrong in the findings: "nobody lists runs as JSON" (a skill does), and a new module for 40 lines less was no gain.
2. **Judging what a run leaves.** 46 found; 30 / 9 / 1. Built: 102, 122, 133 in part. Three loaders of a phase are one, the facts of an earlier part no longer call its gate failed. Wrong: a cost file was said to be published (it never is); two findings asked for opposite things.
3. **State, settings, documents.** 51 found; 21 / 11 / 2. Built: 88, 91, 92, 94, 101, 108, 123. git is asked once per command; two sessions cannot make one phase number twice. Wrong: some tests called doubles held something nobody else holds (kept).
4. **Checkouts and the machine.** 50 found; 22 / 13 / 4. Built: 95, 128. The setup runs a command the way a check is run (355 lines fewer). Wrong: three places that read the list of worktrees look alike and must answer differently.
5. **Plan, sidebar data, walk.** 45 found; 19 / 20 / 0. Built: 98, 107, 109, 110, 121. The check of a plan and the start of a run ask for the same things. Wrong: spellings a reviewer wanted out came from earlier repairs.
6. **The gate and CI.** 45 found; 19 / 17 / 3. Built: 86, 87, 103, 106, 111, 127, 130. The gate on CI is written once; four things wait for the owner that did not before. Wrong: a skipped comment line looked useless and keeps a write from being sent twice.
7. **Texts for agents.** 58 found; 31 / 13 / 3. Built: 124, 126. Closing a phase is numbered steps, a third shorter; a reviewer's brief is 116 words in place of 260; the stop before a run shows what the owner has to do first. Not built, by the owner's word: the shorter forms of the other long texts.
8. **Sidebar and web page.** Not read, by the owner's word of 29 December.

## What Gemini said about the approach
It read each pull request as the last reviewer and agreed with the direction every time ("right shape", "small", "keep the repairs"). Three times it stopped something that Claude's reviewers had passed or caused (on 133 both found nearly the same faults):
- 122: a commit made by hand could look as if it had passed the gate.
- 124: the order of the steps for closing a phase could not be carried out as written.
- 128: a critique seat could have had another worktree removed.
Its standing criticism: "less code" was eaten by explanations in module texts (about 320 lines, listed in the issue), and small helpers are still copied between modules. In its favour against Claude: it follows a text word by word as an agent would. Against it: its allowance ran out several times in two days.

## What went wrong on my side
- Two of the last faults came from the change itself: on 133 the first version took a refusal that quotes a branch name for a lost network, and forgot a worker's open question. Both reviewers saw it before the merge.
- I once started one worker too many.
- An addition I took from a reviewer without a second look (125, cancelled parts) was wrong and was taken out again.

## Where Apex did not fit this work
1. A heal has no way into the wave runs (#117): no `apex wave run`, no close, no record. I wrote briefs, records and hand-overs by hand.
2. A lead that is itself a worker cannot write a second message to a reviewer it started (#118), so each re-check was a new session that read everything again. I take this for the largest cost.
3. One changed word can make a pull request critical, and nobody sees it before the end (#119).
4. A review of an area has no form of its own: the reviewer's text knows only a diff.
5. `apex agent wait` never ended for a worker whose session was gone (#113, repaired in 133). That a worker stands at its usage limit it still does not say (in #134).
6. A reviewer that notes "(diff)" behind a file costs a second reading. The check of one's own report would catch it (in the issue).
7. The record is a JSON file written by hand; a command that builds it from the reports would save most of the hand work of a lead.

## For the owner
Nothing is needed today. Everything that waits stands in one issue of Apex, #134, with the two improvements you said yes to by name. The choices for you are at its end.

## Facts for the question of TypeScript (no plan)
- Apex uses nothing outside Python's standard library; the floor is 3.11. The engine has 17,675 lines, its tests about 35,601.
- About 640 places in the tests call Apex as a command and could stay; about 1,010 call its Python functions and would be written anew. 8 of 73 test files only run commands.
- What talks to the system directly is about 14 matters with two forms each (locks, process groups, a pid that lives, private files, renames over open files). Windows needs job objects and access lists, which a TypeScript program reaches only through a native module or a helper program.
- 12 patterns use a look-ahead, which TypeScript has.
- Three programs outside expect a Python file: plasma's manifest (`bin/apex`), the review gate that other repositories call at a fixed commit, and the Orca plugin. The gate would need its own step to install a runtime.
- Files that other sessions and versions read (`runs/`, `sessions/`, `audit.tsv`, the trailers in commits) fix the formats.
- The sidebar and the web page are TypeScript already.

## Not looked at
- Area 8, since the order of 29 December left it out.
- No run of a real phase from start to close was made with the new state; each piece was tested by itself, by its tests and by CI. The first real phase is the proof.
- Linux and macOS only through CI; a lost network only on Windows.
- The pins of the gate in the other repositories: the coordinator moves them.

## The pull requests, each with its last commit
(129 between them belongs to another session.)

- 86 `12e25f9c` fix(record): a review by Gemini 4 Carbon counts at the gate: engine +1 −1, tests +3 −0
- 87 `ecd47870` fix: Gemini 4 Neon reads, Gemini Helium helps, Gemini 4 Carbon is refused: engine +8 −7, tests +23 −13
- 88 `c8e6719a` perf(config): ask git once per command where the repository is: engine +11 −4, tests +38 −1
- 89 `23e2e219` perf(wait): a waiting command asks Orca only what can still change: engine +17 −13, tests +20 −8
- 90 `f3acfbcf` fix(run): an Orca fault that passes pauses the run, whichever call meets it: engine +12 −9, tests +40 −19
- 91 `5f23f284` fix(state): a folder name of .apex/ holds letters, digits, dots, hyphens and underscores: engine +39 −16, tests +83 −2
- 92 `af994c19` refactor: which models are used is a setting, and the gate reads the maker: engine +16 −20, tests +30 −21
- 93 `34dcde31` fix(report): a done report names the branch the run made for its worker: engine +8 −8, tests +26 −1
- 94 `dd685c59` refactor: four parts nobody uses go: engine +14 −211, tests +40 −91
- 95 `f85de5e2` refactor(setup): the worktree setup runs a command the way a check is run: engine +32 −192, tests +70 −265
- 96 `6eb11627` refactor(wave): apex wave revert and --revert go: engine +55 −157, tests +67 −233
- 97 `9c0e4d90` refactor: the wave commands know one way to run: engine +131 −255, tests +130 −253
- 98 `336ab500` fix: repairs of the walk and of the sidebar's data: engine +68 −30, tests +242 −1
- 99 `a09b93b3` feat(stage): a phase finished outside the steps can be closed; the last factory leftovers go: engine +82 −98, tests +175 −138
- 100 `961bce2f` fix(run): how a run waits for Orca, hears answers and is removed: engine +191 −221, tests +551 −34
- 101 `0e8dd7c6` fix(docs): a save takes every file its branch tracks, and asks origin once: engine +43 −33, tests +209 −10
- 102 `7a8dbda4` fix(wave): what a wave leaves is judged by what is true: engine +122 −105, tests +293 −47
- 103 `7e77a55e` perf(ci): one run per commit, two test files side by side: engine +0 −0, tests +52 −1
- 104 `3a67a332` fix(run): the orchestrator's reply is the answer, and three small ends of a run: engine +70 −24, tests +272 −18
- 106 `f8622ec0` fix(gate): repairs in the commands around the review gate: engine +81 −55, tests +124 −84
- 107 `6c3af633` fix(sidebar): the parts of a closed phase show as done: engine +0 −0, tests +0 −0
- 108 `c035b361` refactor(state): the state layer and the settings, 71 lines fewer and small faults gone: engine +120 −191, tests +214 −47
- 109 `419d0f12` fix(sidebar): a part in review is current, a cancelled phase says so: engine +0 −0, tests +0 −0
- 110 `7ddec9dd` fix(sidebar): a closed phase in view is done, a cancelled one's old run needs nobody: engine +0 −0, tests +0 −0
- 111 `454e58cf` refactor(gate): the recipe's protected paths, the status text and what a record is: engine +84 −67, tests +106 −16
- 121 `fd256018` refactor(plan): the check of a plan says each rule once and reads a part as the run does: engine +145 −163, tests +226 −172
- 122 `9b6773ad` refactor(wave): judging what a wave leaves, 87 lines fewer and three faults gone: engine +210 −296, tests +89 −95
- 123 `01824925` test: one case for each rule, none for what was deleted: engine +0 −0, tests +112 −357
- 124 `9fa20d34` docs(texts): the agent texts say what holds, and one rule for what is published: engine +0 −0, tests +14 −5
- 125 `031b261f` fix(wave): repairs of a run, its removal and its closing review: engine +64 −29, tests +244 −13
- 126 `4142c097` fix(texts): the stop shows what the owner must do, and an agent is told each thing once: engine +38 −55, tests +101 −42
- 127 `2481d2d3` refactor(gate): the gate on CI is written once: engine +199 −199, tests +130 −79
- 128 `06336d0f` refactor(wave): preparing a run asks git less, and a seat is removed as it was made: engine +171 −158, tests +281 −10
- 130 `ab01b099` fix(tags): one rule for the globs of the catalogues, and a reviewer for the agent guide: engine +26 −20, tests +44 −13
- 131 `09dc17b3` refactor(run): one reader of the runs on disk, and a run asks less: engine +140 −202, tests +208 −95
- 133 `8b7cc650` fix(wave): a short network drop and a worker whose session is gone no longer cost a run: engine +75 −35, tests +216 −10
