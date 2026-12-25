---
title: Install Apex
description: Install the Apex plugin for Claude Code, configure a project with or without Plasma, and verify the setup.
---

Installing Apex has two parts: you add the plugin on your machine once, then add its settings in each project that uses it. You can do this with Plasma, which writes the settings for you, or without Plasma using two small files of your own.

## Before you start

Apex runs on Linux, Windows, and macOS. You need:

- `git` and Python 3.11 or newer. On Windows, also install Git for Windows and make sure `python` or `py` is found in a terminal.
- Claude Code.
- `shop` as a git repository with at least one commit.
- A command that tests the project. On Windows it runs in Git's Bash, so write it as for Linux.
- For building code: the Orca app and its `orca` command (install the app, then its command line in Orca's Settings). In Claude Code, talking and planning work without it. In Codex and Antigravity, you need it from the first talk on; see [Use Apex from Codex or Antigravity](#use-apex-from-codex-or-antigravity).
- For pull requests: `gh`, logged in with `gh auth login`, and permission to push.

## Install with Plasma

Install [Plasma](https://plasma.danitrrga.com/docs/install/) first (Windows needs Developer Mode on).

Add the Apex plugin once per computer:

```sh
plasma plugin add danitrrga/apex
```

If Plasma already knows `shop`, add these fields to its project file:

`~/stack/config/projects/shop.claude.json`

```json
  "plugins": [
    "apex"
  ],
  "checks": [
    "npm test"
  ],
  "worktree_setup": [
    "npm ci"
  ]
```

`checks` lists the commands that must pass; leave it empty when `package.json` has a `test`, `lint`, `typecheck`, or `build` script. `worktree_setup` lists what a fresh copy of the code needs, such as installing packages.

Write the settings into `shop`:

```sh
plasma sync shop --apply
```

If Plasma does not know `shop` yet, register it instead of editing the file first. Without `--apply`, the command only says what it would do:

```sh
plasma project add ~/code/shop --plugin apex
```

With `--apply`, it also changes repository settings on GitHub and opens a pull request when `shop` has a `github.com` `origin` and `gh` is logged in as admin. Pass `--no-guard` to leave that out; see [Protect a repository](https://plasma.danitrrga.com/docs/protect-a-repository/).

```sh
plasma project add ~/code/shop --plugin apex --apply
```

Add `checks` and `worktree_setup` to `~/stack/config/projects/shop.claude.json` as above. Then run `plasma sync shop --apply`. Commit the files that were added. These are `.apex/`, `.github/`, and `lefthook.yml`, and in a Node.js project that uses pnpm or has no lock file yet also `pnpm-workspace.yaml`. `git status` shows you what is left. If a commit on `main` is refused, commit on a branch.

Plasma writes `.claude/apex.json`; do not edit it, because syncing overwrites it. For the one-time GitHub protection that merges a pull request after its review, follow the same [repository protection steps](https://plasma.danitrrga.com/docs/protect-a-repository/).

## Install without Plasma

Run these two commands to register the marketplace and install Apex:

```sh
claude plugin marketplace add danitrrga/apex
claude plugin install apex@apex
```

Apex is then active in every project of yours.

Create the project config inside `shop`:

`.claude/apex.json`

```json
{
  "schema": 1,
  "project": {
    "checks": [
      "npm test"
    ],
    "default_branch": "main"
  }
}
```

If a fresh copy needs packages installed, also add `"worktree_setup": ["npm ci"]` inside `project`.

Create the local Claude Code settings inside `shop`:

`.claude/settings.local.json`

```json
{
  "worktree": { "baseRef": "head" },
  "permissions": {
    "allow": [
      "Bash(apex:*)",
      "Bash(gh pr edit:*)",
      "Bash(git worktree remove:*)",
      "Bash(git branch -D apex/*)"
    ]
  }
}
```

Setting `baseRef` to `"head"` starts each agent's copy from the work branch instead of `main`; without it, building is refused. The permission rules only spare you questions. To set up GitHub by hand, see [Use it without Plasma](/docs/use-it-without-plasma/).

Tell git to leave out what belongs to your computer:

`.gitignore`

```text
.claude/settings.local.json
.claude/worktrees/
```

Then commit `.gitignore` and `.claude/apex.json`, because Apex tests only what is committed.

## Check that it works

Open a new Claude Code session in `shop`. Type `/apex:` and check that Claude Code lists `discuss`, `premortem`, `execute`, `heal`, `recap`, `catch-up`, `gather-context`, `wayfinder`, and `setup-documents`. [Skills](/docs/skills/) says what each one is for.

Ask the agent to run `apex discuss`, which reads only. Its `config:` line must name your file; `none, defaults` means Apex did not find it.

Ask the agent to run `apex verify`:

```text
apex verify: running 1 check from the project at 0909c3b
apex verify: passed npm test · 6.3 s
apex verify: verified at 0909c3b · 1/1 checks
[...]
```

The output must contain `verified at [...]`. Failing tests here would stop your first build. In your own terminal `apex` is usually not found; that is normal, because Claude Code brings the command into its sessions.

## Use Apex from Codex or Antigravity

You can also talk to Apex in Codex or Antigravity. The files, the stages, and the commands are the same, so you can begin a phase in one program and go on in another. Plasma sets this up when the program is switched on there; see [Coding agents](https://plasma.danitrrga.com/docs/coding-agents/).

Two things are different:

- **You ask for a skill by its name.** There are no commands that begin with `/apex:`. Write, for example, "use the skill discuss: customers can save an address", later "premortem", and then "execute".
- **You need Orca from the first talk on.** Claude Code can start helpers inside its own session. The other two cannot, so Apex starts each helper as an agent in Orca, also the ones that only read your project or check the plan.

The agents that read, plan, build, and review still run in Claude Code, whichever program you talk in, and only the second reviewer runs in Antigravity. To give a role to another program, change `agents` in [Settings](/docs/settings/).

## See the agents at work

Orca can show you a panel with the agents of a phase, its plan, its pull requests, and its cost. You load it once; see [Watch it in Orca](/docs/watch-it-in-orca/).

## If it does not work

### `apex verify: the tree has uncommitted changes, so this run could not prove the commit: commit first and run again`

Apex tests a commit, never a folder with loose changes. Commit what `git status` lists, or add it to `.gitignore`, then run it again.

### `apex: no .claude/apex.json at ~/code/shop/.claude/apex.json; using defaults`

The project config is missing. With Plasma, run `plasma sync shop --apply`; without Plasma, create `.claude/apex.json` as shown above.

### `apex worktree: the default branch of ~/code/shop is not known: set project.default_branch in .claude/apex.json`

A repository without a remote has no detected default branch. Add `"default_branch": "main"` under `project` in `.claude/apex.json`.

### `apex wave new: worktree.baseRef is absent, not head: [...]`

Worktrees require `baseRef` set to `"head"`. Add `"worktree": { "baseRef": "head" }` in `.claude/settings.local.json`.

### `apex wave new: orca is not on PATH: [...]`

The `orca` command is missing. Install the Orca app and its command line from Orca's Settings.

### `no checks defined: [...]`

No test command is configured. Name your test command in `checks`.

For other messages, see [When something breaks](/docs/when-something-breaks/).

## Update and next steps

To update Apex later, run `plasma plugin update apex --apply` with Plasma, or `claude plugin update apex@apex` without it. The first command stops while a run of Apex is open and names the run. Finish or drop it, then run the command again.

Continue to [Your first piece of work](/docs/your-first-piece-of-work/).
