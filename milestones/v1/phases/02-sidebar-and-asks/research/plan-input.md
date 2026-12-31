# What the plan has to hold

Written by the orchestrator on 2026-12-31, from the pre-mortem, the claim check, the factory chat and the owner's bot. The decisions are in `../context.md`; this file only says what must not be forgotten.

## Order and merges

- The small Python pull request goes in first. The factory phase of Plasma (v2/07) is building now: its 07.1, 07.3 and 07.4 come to master together, after 07.4. None of them changes `cost.py`, `plan.py` or `commands/stage.py`. Its runs take `origin/master` in before their first wave, so what this phase merges reaches it at its next run.
- Shared files: `.github/workflows/checks.yml` (their job is called `TypeScript` and covers `src/` only; ours is a job of its own), `docs/agent-guide.md`, `AGENTS.md`, `NOTICE`, `lib/apex/routes.py`, `skills/execute/SKILL.md` ("Issues", its step 5, is theirs), `skills/heal/SKILL.md` (one pointer is theirs).
- The readable mail titles go in last. The skill texts, the guide and four test files show or compare them, and an answer finds its question by the thread of the mail, so the thread must not change.
- `apex panel` stays. Its removal is an issue.
- An installed Apex refuses a plan with `title`, so the plans of this phase do not use the key.
- The guide names the file that `apex stage` writes, its shape and who reads it: the factory's 07.7 has to carry it.

## Merging and going live

- Any `package.json` or lock file, `.github/**` and `orca/orca-plugin.json` make a pull request critical: the owner merges it. So say for each pull request who merges, and keep the critical things in as few as possible.
- The new page is live when the pin of Apex moves (the owner's settings repository, or `plasma update`), which is refused while a run is open anywhere. The lead asks the factory chat for a moment between two runs.
- `orca plugin dev reload` reads the plugin again; a new capability needs a new approval by the owner.

## To try first, before anything is built on it

1. `orca agent list`, `show` and `read` from the worker of the plugin. It is the one trial that could turn the plan over.
2. One card in a real chat, made the way the skill would make it. Apex is Python and needs no Node: say what makes the page of a card.
3. How Orca's row shows the subject of a mail. If it shows none, the mail titles do nothing, and the owner hears it.
4. One reading for a phase of 200 agents, against the limit of one second. The three calls run side by side.
5. A click on a working agent: its tab, or else its workspace. Today's code looks in the newest run only, and names of units repeat.

## Parts in other repositories

The decision page lives in the design plugin, the consent window in Plasma. Apex's settings name no other repository, and one close over two repositories mixes their records (apex issue 134). Neither may enter this phase's shared close. The design plugin has no workflow that runs its tests, and it is a linked checkout here. The consent window is a critical path of Plasma, and its test does not run on Windows.

## Checks and tests

- No type check exists: `orca-ui` has no `typescript`, `orca/tsconfig.json` extends types that Orca writes and git ignores, and no job runs `orca/` or `orca-ui/`. `npm run check` compares three files of the bundle: a font file would go unseen.
- Few tests, each of something a person would see break, none waiting for a clock. The settled page's states are the table of cases.
- The page is held against `demo/settled/sidebar.html` state by state, at 280, 340 and 520 px, in dark and light.

## Touched and easily forgotten

`README.md`, `docs/agent-guide.md` (27-28, 518-529, 575-589, 614-618, 708), the website pages `watch-it-in-orca.md`, `commands.md` and `fix-something-small.md`, `NOTICE` (the licence of the font), the status chip and the keys of today's sidebar, `sidebar.action` and its tests, the description in `orca-plugin.json`, `templates/heal/status.md`.

The lines of the 13 closed heals go into documents of two repositories. They are the lead's own work, not a task of a wave.

## For the owner, in the plan

- What is built first, and what they see after each part.
- What they do, and when: merges, one approval in Orca, the moment on Linux.
- An estimate for each part as a share of a Claude week, made like the one in the factory's `plan.md`, with how sure it is.
- What is left to decide. The aim is nothing but the word to start.
