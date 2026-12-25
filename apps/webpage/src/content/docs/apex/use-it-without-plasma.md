---
title: Use it without Plasma
description: Run Apex on its own by writing its configuration files and handling git cleanup and GitHub setup by hand.
---

Apex is a plugin of its own. Plasma does not change how Apex works; it writes the settings and handles the chores around it. Every command and every file in `.apex/` stays the same.

Running Apex alone is enough for one project on one computer with one coding agent. Across several projects, you write and maintain each file by hand in every repository. Install Apex and create the two configuration files first; see [Install Apex](/docs/install/).

## What the two files are for

`.claude/apex.json` sits in the main folder of the repository and holds your project settings:

- Your `default_branch` setting is needed in a repository without a remote. Without it, talking and planning work, while building is refused.
- Your `checks` setting can be left out when `package.json` already has a `test`, `lint`, `typecheck`, or `build` script.
- Your `worktree_setup` setting runs commands to install packages in each new build folder.

`.claude/settings.local.json` holds your `baseRef` setting. Without it, building is refused.

## What goes into git

Set up `.gitignore` as shown in [Install Apex](/docs/install/). Commit `.apex/` and `.claude/apex.json` as well. Because `.claude/apex.json` holds no paths from your computer, other clones can share the same settings.

## Finish without GitHub

Without GitHub, the session prints the merge command instead of running it. Run these commands to finish, replacing `PATH` with the phase's build folder (under `~/orca/workspaces/shop/` when using Orca):

```sh
git merge --no-ff -m "customers can save an address" apex/v1-01-customer-address
git worktree remove PATH
git branch -d apex/v1-01-customer-address
```

After merging on GitHub instead, run `git pull --no-rebase` in place of the first line, then run the other two lines.

## With GitHub

With GitHub, Apex opens the pull request, runs the review, and posts the review record, and you merge the pull request yourself as long as the gate is not set up.

Enabling automatic merge and the `Review gate` check takes four settings on GitHub: turning on "Allow auto-merge", adding a workflow that calls Apex's `review-gate.yml`, adding a rule on the default branch requiring the check, and on a public repository setting an Actions policy that lets that workflow run. The workflow to copy is `.github/workflows/review-gate.yml` of Apex's repository, and the review gate part of `docs/agent-guide.md` there says what goes in. The tried way to configure this is through Plasma; see [Protect a repository](https://plasma.danitrrga.com/docs/protect-a-repository/).

## Without Orca too

Without Orca, discussion and planning still work in Claude Code, while multi-agent building and the final review do not. In Codex and Antigravity, discussion and planning require Orca as well; see [Install Apex](/docs/install/). You can still ask Claude Code to implement the finished plan directly:

```chat
build the plan in .apex/milestones/v1/phases/01-customer-address/plan.md, one task after the other, test first
```

## What you do by hand

| Plasma does | By hand |
|---|---|
| Writes `.claude/apex.json` in each project | Write it in each repository |
| Sets `baseRef` and permission rules | Edit `.claude/settings.local.json` |
| Keeps agent folders and local settings out of git | Maintain `.gitignore` |
| Sets up the gate and updates it to newer versions | Configure and update GitHub yourself |
| Shows what is missing with `plasma doctor` | Learn what is missing from refusals |
| Clears merged branches with `plasma prune` | Run the git commands above |
| Sets up Apex in Codex and Antigravity | Handled by Plasma; see [Coding agents](https://plasma.danitrrga.com/docs/coding-agents/) |

## If something goes wrong

### A message tells you to run `plasma sync`

Follow the other half of the message and edit the file directly. Some messages name only Plasma's files; change the same setting in `.claude/apex.json` instead.

### `config: none, defaults` when the file exists

Move `.claude/apex.json` to the main folder of the repository. Apex does not read it from a worktree or a subfolder.

### A setting has no effect

Check the spelling of the key. Most misspelled keys have no effect and print no message, though a misspelled role or size under your `models` or `agents` setting is refused by name.

## Taking Plasma later

When you add Plasma later, it refuses to write `.claude/apex.json` while git tracks the file, stopping with `NOT written: tracked by the repo`. First copy what sits under the `project` section into your Plasma project file, and move your `models`, `rounds`, `limits`, and `agents` settings into `plugin_settings.apex` there. Take `.claude/apex.json` out of git with `git rm --cached .claude/apex.json` and commit, then add the project to Plasma.
