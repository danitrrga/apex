---
name: factory-issue
description: Sends work from a discuss, or from the conversation, to the factory as GitHub issues, and only what passes the closed list. Use when the owner wants to hand the factory a bug or a mechanical change.
disable-model-invocation: true
---
<!-- referent: mattpocock/skills skills/engineering/to-tickets/SKILL.md @4ae2317ddb22; differs: the tickets are not sliced or ordered (one issue per task, no blocking edges), the closed list decides what may be offered before anything is drafted, and the issue is created only after the owner's own confirmation -->

The factory builds what you send with nobody watching, so offer only what the closed list lets through.

1. Run `apex discuss --json`. Exit 1 means the framework is off here: say so and stop. Work from the phase in `bound.phase_dir` (its `context.md`), or from this conversation when none is bound. Note `factory_ui_bugs`.

2. **Check each task against the closed list before anything else.** It passes only if it is:
   - a change that fits a row of the plugin's `data/mechanical.tsv` (not written yet; `apex path` prints it once it is) and none of what that row's `not` column excludes;
   - a bug with a known reproduction (the factory's intake checks it). The risk of the work does not limit what the factory builds: a pull request whose parcel is critical is built like any other and waits for the owner's merge;
   - a UI bug with a mechanical fix, when `factory_ui_bugs` is `true` and the owner has screenshots of it. That flag is the only switch (true once the project's image passed its checks): look at nothing else. A mechanical change to what a person sees on a screen needs the flag as well: the intake sends it back otherwise.

   The intake reads the same file: read it, do not copy its rows. Until it exists, only the second kind passes.
   What fails (a feature, a setting outside the list) is not offered. Tell the owner in plain words what does not pass and why, and that it stays in his session.

3. Write one issue per task when the owner decided to split the work, in English. Each is a file in your scratch folder: the title on the first line, and under it the body, with the headings `## Context`, `## Reproduce`, `## Expected`, `## Out of scope`, `## Evidence` and `## Origin`. Put the lines of `## Decisions` of the phase's `context.md` in Context under "Decided by the owner". Each must stand alone for a reader who never saw this conversation. A UI bug carries its screenshot paths in Evidence (without them it is not offered) and says in Origin that the discuss marked it `ui`. In a public repository (`gh repo view --json visibility`) give each decision in your own words and quote nothing the owner said, and cite a screenshot by its file name, not by its path on this machine.

4. Choose the repository of each issue by step 2 of `Issues` in `$(apex path skills/execute/SKILL.md)`. Show every issue to the owner in one message, with the repository each goes to and whether it is public, in the form of `$(apex path skills/discuss/references/playback.md)`: the problem, what we're building in a sentence or two, and call outs for the bets you made without asking. Create only after his own yes to what you showed. A reviewer's approval is not one, and neither is a change he asks for: show the revised issues again and wait.

5. List what is open first, always, as step 3 of `Issues` says (without the label, which would hide an issue that lacks it), and create only what is not there. Tell the owner the number of one that is already open: it goes to the factory only with the label `factory`, added after his yes (`gh issue edit <number> --add-label factory`). Check each file and publish it as step 4 of `Issues` says, with `--label factory` added to its `gh issue create`, and relay each URL it prints. One that step 2 sends to another, private repository goes there without that label, because the factory does not build it; with no private repository named, file nothing and tell the owner. When `gh label list --search factory` does not show the label, make it first with `gh label create factory`. Tell the owner if it fails twice. When the work came from a phase and every task has its issue, run `apex phase remove <phase_dir>`: the issues now hold what was decided.

6. Reply `{status: done, reason: "sent to factory: <issue numbers>"}`.
