---
title: Use it in a team
description: Share an Apex repository across two or more people using issue-numbered phases and a separate documents branch.
---

This setup is for two or more people using Apex on the same repository. Each phase takes the number of an issue and belongs to the person who created it. Every time a session saves documents in `.apex/`, Apex pushes them to a separate `apex-docs` branch, and `apex phase list` fetches what others pushed first. Others see a phase only once its documents are saved; the session saves them when you say `execute`, not during the talk. To show a phase earlier, ask your session to save its documents. In the meantime, the issue number keeps two people from making the same phase.

The talk, the stop, and building still run on the phase owner's computer. In `shop`, Ada makes phase 42 for saving customer addresses while Ben makes phase 43 for gift cards.

## Switch it on

One person sets up the repository first. See [Set up a team project](https://plasma.danitrrga.com/docs/set-up-a-team-project/) for the team file and how others join.

With a `github.com` `origin`, Apex installed, and `gh` logged in as an admin, the next command also changes settings on GitHub and opens a pull request.

```sh
plasma project add ~/code/shop --team --plugin apex --apply
```

This writes your `team`, `plugins`, `default_branch_protected`, and `docs_branch` settings into `.claude/plasma-project.json`. Your `docs_branch` setting is not written when git already tracks `.apex/`, for example because one person used Apex alone before; moving the documents then is work by hand under "Moving the documents" in `docs/agent-guide.md` of Apex's repository. If Plasma already knows `shop`, the command refuses with `shop is already registered`; write the team file by hand as the linked page describes.

The command opens a pull request that sets up the gate. Merge it, then run `plasma guard shop --apply` once more. Only then is `Review gate` required, and only then does GitHub merge by itself; without that step, you merge. Commit the new files on a branch and merge them through a pull request, because `main` takes changes only through pull requests once protected.

Without Plasma, write `"team": true` and `"docs_branch": true` under the `project` section of `.claude/apex.json` and commit it once. Each clone also needs its own `.claude/settings.local.json`; see [Install Apex](/docs/install/). Every clone also needs a name and email address configured in git.

## Set up each clone once

Run this step once per clone after the default branch is on the remote.

The documents in `.apex/` go to the remote on every save, and in a public repository anyone can read them, so write nothing private into them.

Your name and your email address go with them. In a team, Apex writes both into the log of every phase you make or take over, so that the others see whose it is, and git writes them into every commit. In a public repository everybody can read them. If you do not want to show your address, set another one in this clone before you save anything; GitHub gives you one that hides yours, under Settings, then Emails. Do it before your first phase, because Apex recognizes your phases by that address.

Ask the agent in a session to run `apex docs branch`:

```text
the documents of .apex/ are pushed to the branch apex-docs of origin each time they are saved, and in a public repository everyone can read them
set up: .apex/ is a worktree of apex-docs
```

After this, `git status` in your code folder no longer shows `.apex/`.

Do this before you make your first phase or heal. [If something goes wrong](#clone-is-not-set-up-for-apex-docs) says what happens otherwise.

## Begin a piece of work

Open an issue first so its number names the phase, then start the talk in the agent's chat:

```text
/apex:discuss #42 customers can save an address
```

Apex creates `.apex/milestones/v1/phases/42-customer-address`.

## See what others are doing

Ask the agent to run `apex phase list`:

```text
[...]
v1/42-customer-address  -  open  ada@example.com Ada [...]  (yours)
v1/43-gift-cards  -  open  ben@example.com Ben [...]
```

You can read what teammates have saved in their `context.md` and `plan.md`. Two phases changing the same files meet only at the pull request, since no check compares files across phases.

## Who decides and who merges

The phase owner answers questions and decides at the stop. Agent reviews work as they do for one person. Teammates can review each other on the pull request, though nothing waits for them and GitHub's "Approve" does not count for the gate. Who may merge is agreed by the team and configured in GitHub.

A critical phase needs somebody with admin rights on the repository. The gate never turns green for it, and with the rule that Plasma sets up, only an admin can merge past a check that still waits. If you own the phase and are not an admin, everything works up to the pull request, and an admin of your team reads the change and merges it.

Below critical, GitHub merges without a second person. To make a pull request wait for a person, set the `review` label or configure the `owner_merges` setting; see [What the gate lets through](/docs/what-the-gate-lets-through/).

## Take over a phase

Apex refuses to work on another person's phase and names `apex session attach --take`. Ask the owner first, then tell your session to take it over. The documents come along, code comes only when pushed, and any active agent run stays on the other computer.

## If something goes wrong

### Fetch from origin failed

If you see ``not pulled: fetch from origin failed ([...]): run `git pull` when it is reachable`` on a computer where the documents are already set up, Apex still makes the new phase from what is on disk. Run `git pull` once you are online, and do not start the phase again.

### Phase number is already taken

If you see `[...] already has a phase numbered 42: 42 is taken`, run `apex phase list` to see whose phase it is.

### Clone is not set up for `apex-docs`

If a clone was never set up, a new phase or heal prints this line:

```text
the documents are on the apex-docs branch (project.docs_branch) but this clone is not set up: run `apex docs branch`
```

What happens next depends on the clone, so look before you start again:

- **There is no `.apex/` folder, and the others have saved documents.** Nothing was made.
- **There is an `.apex/` folder, or nobody has saved anything yet.** The phase or heal was made anyway, on your computer only.

Ask the agent to run `apex docs branch`. If it lists a file that `apex-docs` holds with other words, move that file out of `.apex/` and run the command again; you can bring your changes back by hand afterwards.

Then ask for `apex phase list`. If your phase or heal is in the list, go on with it: the next save publishes it. If you started it again, you would have it twice. Only if it is missing, start again.
