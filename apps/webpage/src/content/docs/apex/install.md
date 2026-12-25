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
- A command that tests the project. On Windows it runs in Git Bash, so write it using Linux syntax.
- For building code: the Orca app and its `orca` CLI (install the app, then enable its CLI in Orca's Settings). In Claude Code, discussion and planning work without Orca. In Codex and Antigravity, you need Orca from the start; see [Use Apex from Codex or Antigravity](#use-apex-from-codex-or-antigravity).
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

If Plasma does not manage `shop` yet, register it instead of editing the file first. Without `--apply`, the command only previews what it would do:

```sh
plasma project add ~/code/shop --plugin apex
```

With `--apply`, it also updates repository settings on GitHub and opens a pull request if `shop` has a `github.com` `origin` and `gh` is logged in as an admin. Pass `--no-guard` to skip that; see [Protect a repository](https://plasma.danitrrga.com/docs/protect-a-repository/).

```sh
plasma project add ~/code/shop --plugin apex --apply
```

Add `checks` and `worktree_setup` to `~/stack/config/projects/shop.claude.json` as above, then run `plasma sync shop --apply`. Commit the added files: `.apex/`, `.github/`, and `lefthook.yml` (plus `pnpm-workspace.yaml` in a Node.js project that uses pnpm or has no lock file yet). Run `git status` to see what remains uncommitted. If committing directly to `main` is blocked, commit on a branch.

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

Open a new Claude Code session in `shop`. Type `/apex:` and check that Claude Code lists `discuss`, `premortem`, `execute`, `heal`, `recap`, `catch-up`, `gather-context`, `wayfinder`, and `setup-documents`. See [Skills](/docs/skills/) for what each one does.

Ask the agent to run `apex discuss`, which reads only. Its `config:` line must name your file; `none, defaults` means Apex did not find it.

Ask the agent to run `apex verify`:

```text
apex verify: running 1 check from the project at 0909c3b
apex verify: passed npm test · 6.3 s
apex verify: verified at 0909c3b · 1/1 checks
[...]
```

The output must contain `verified at [...]`. Failing tests here will stop your first build. In your own terminal, `apex` is usually not found; that is normal, because Claude Code makes the command available inside its sessions.

## Use Apex from Codex or Antigravity

You can also talk to Apex from Codex or Antigravity. The files, stages, and commands are the same, so you can start a phase in one agent and continue it in another. Plasma configures this automatically when Codex or Antigravity is enabled; see [Coding agents](https://plasma.danitrrga.com/docs/coding-agents/).

Two things work differently:

- **You invoke skills by name.** There are no `/apex:` slash commands. Instead, write something like "use the skill discuss: customers can save an address", later "premortem", and then "execute".
- **You need Orca from the very first discussion.** Claude Code can launch helper subagents inside its own session. Codex and Antigravity cannot, so Apex launches every helper as an agent in Orca, including helpers that only read the project or check the plan.

Regardless of which agent you chat in, the agents that read, plan, build, and review still run in Claude Code, with only the second reviewer running in Antigravity. To assign a role to a different agent, edit `agents` in [Settings](/docs/settings/).

## See the agents at work

Orca can display a panel showing a phase's agents, plan, pull requests, and cost. Load the panel once; see [Watch it in Orca](/docs/watch-it-in-orca/).

## If it does not work

### `apex verify: the tree has uncommitted changes, so this run could not prove the commit: commit first and run again`

Apex always tests a committed state, never a working tree with uncommitted changes. Commit the files shown by `git status` or add them to `.gitignore`, then run the check again.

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

To update Apex later, run `plasma plugin update apex --apply` with Plasma, or `claude plugin update apex@apex` without it. The first command stops and names the run if an Apex run is open; finish or drop that run, then run the command again.

Continue to [Your first piece of work](/docs/your-first-piece-of-work/).
