---
{"verdict": "objections", "security_review": true, "round": 6}
---
## Verdict
objections: the link of a folder to its project (02.8 and 02.9) gives what `context.md` asks for, but for six points, two of which would have kept it from working. All six are answered in the two plans as they stand now, so the building can start without another round.

This round judged only `02.8-folder-link/plan.md` and `02.9-folder-link-plasma/plan.md`. A Gemini seat read both against the code of the worker, the reader, the page and Plasma's generator; the lead checked each point and changed the plans. Rounds 1 to 5 stand for the other parts.

## Findings
- blocker 02.8: in a folder that is no phase's, with nothing at work, the page says "No open phase" and offers no way to the list / evidence: `view` in `read.ts` is null and the picture holds no item then / settled: the view falls back to the item that was at work last (C3, a case in `read.test.ts`)
- blocker 02.9: `_write_file` as it is would overwrite a tracked file in a bot's repository, write the plugin's block into its `.gitignore`, and write a whole settings file / evidence: `tracked_generated` answers no for a bots file, `load` and not `load_for` is asked / settled: the safe writing becomes one small function that both use
- warning 02.8: `homesOf` touches the disk before Orca's list is read, and a real path and Orca's path of one project can differ / evidence: `readOnce` in `worker.ts` asks `homesOf` first; `same` compares letters and slashes only / settled: the list first, only Orca's own path is resolved and handed on
- warning 02.8: two milestones with the same number look alike in the list when neither has a name / evidence: the card in `List.tsx` shows number, count and name / settled without a change: the ones that meet here have names, and nothing new is wanted on the screen
- warning 02.9: a project that sets the key itself gets a wrong message, or none / evidence: `overlay_error` in `plasma/plugins.py` compares with the stack's table / settled: `overlay_error` says where it belongs
- warning 02.9: a bot's folder that is not on this computer would fail every sync there, and a wrong member would be named once for each project / evidence: `setup_folders` lists the disk, `document` runs for each project / settled: passed over without a `!`; one line for the run. The groups have no names any more

## Criteria
- 02.8 C1 to C3 and 02.9 C1 and C2 can each come out false.

## Checked
Without a group no file changes. An older Apex reads a file with the new key. `plasma uninstall` and `plasma doctor` know the new file of a bot's folder by its claim. Paths with `\` and a folder outside every repository work while something is at work.

## Needs from the owner before executing
None. The line in the stack, once both parts are merged, is a pull request there, which waits for them as every change of the stack does.
