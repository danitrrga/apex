---
title: Watch it in Orca
description: Follow agents at work in Orca through their tabs and the Apex panel, see what is reported to you, and what a phase costs.
---

While Apex builds, several agents work at once, each in a folder of its own. You do not have to watch them: your chat tells you when something needs you. When you want to look, Orca shows you everything in two places, the tabs and the Apex panel.

The tabs are there without any setup. The panel is a plugin for Orca that you load once.

## The tabs

| Tab | Shows | Close it? |
|---|---|---|
| Your chat | The session you talk to | After closing it, start `/apex:execute` in a new session once the run has ended |
| `apex run 01-customer-address` | The program that builds: one line for each step | Not before its last line |
| `apex close 01-customer-address` | The program that runs the final review | Not before its last line |
| One tab for each agent | What that agent reads, writes, and runs | No, the program closes its work when it is done |

The `apex run` and `apex close` tabs stand in the row of the phase in Orca's sidebar, not beside your chat. The agents have rows of their own below it, named after the part and the task, such as `01-T1`.

### The tab `apex run`

It opens when you type `/apex:execute`. First come the tests on the untouched code, then the agents, then the tests on the joined work. Its last line says how it ended:

```text
run 01-customer-address-b3cf56c-1 done: the gate passed on 342d70d5
```

`done`, `failed`, or `needs-owner` stands there, and why. If you close the tab earlier, the program stops, but nothing is lost: start `/apex:execute` again. Each time a stopped run is picked up, it gets another tab. The old ones do nothing any more, and you can close them.

See [How agents build it](/docs/how-agents-build-it/) for the lines in between.

### The tab `apex close`

It opens after the last part, for the review of the whole change. A change of low severity needs no review, so there the tab says so and is done.

For every other change, the program first brings the newest `main` from the remote into the branch of the phase. If something came in, it runs your tests again. In a repository without a remote there is nothing to bring in. Then the reviewers start, each as an agent with a row of its own:

```text
Parcel: medium []: src/address.mjs matches no tag
[...]
worker r1 started (reviewer, opus)
worker r1-sec started (security-reviewer, opus)
worker r1 done
worker r1-sec done
review findings: 2 found, 1 to fix, next fix
worker fix-1 started (executor, sonnet)
worker fix-1 done
[...]
worker r2-recheck started (reviewer, opus)
worker r2-recheck done
review findings: 0 found, 0 to fix, next done
[...]
```

*Parcel* is Apex's word for the whole change together with its severity. `r1` is the reviewer of the first round, `r1-sec` the one who looks at safety, who is here because the plan asked for it, `fix-1` the agent that repairs, and `r2-recheck` the fresh reviewer who reads only the repair. A second reviewer from another model maker is called `r1-review`.

A reviewer has 60 minutes, and the one who sorts the findings has 15. See [How reviews work](/docs/how-reviews-work/) for what they look at.

### The tab of an agent

Open it to see what an agent is doing right now. You need it when an agent asks for a login or a permission, because only you can give that, and you give it there. Everything else you say in your own chat. Your chat passes it on.

## The Apex panel

The panel shows the phase of the workspace you are looking at: who works, on what, for how long, and at what cost. A small chip in Orca's status bar sums it up in one line: the phase, its stage, how many agents run, and how many need you.

Press the chip to open the panel.

### Load it once

You need Orca 1.4.291 or later. The panel is part of Apex, in the folder `orca` of the plugin. With Plasma, load it with this command in your own terminal; without Plasma, see [Load it without Plasma](#load-it-without-plasma) for the folder.

```sh
orca plugin dev load "$HOME/.plasma/plugins/apex/orca"
```

Nothing of it runs yet. Orca first prints what you would allow, and that is a lot, so read it:

- **The plugin runs its own code on your computer, with all the rights of your account.** It can do what you can do there, not only what the panel shows. Allow it only if you trust Apex as you trust any other program you install.
- It reads your projects and workspaces, with their names, branches, folders, and the state of their agents, and the terminals in them. It is told when any of this changes.
- It opens and renames workspaces, hides projects from Orca's sidebar or shows them again, brings terminals to the front, opens files in Orca, and runs Orca's own commands.
- It is told whenever an agent has used a tool, such as reading a file or running a command.

The buttons on pull requests also use `gh` with your login on GitHub.

Orca prints a fingerprint with it, a code for this plugin with this access. If you agree, run the command again with that code:

```sh
orca plugin dev load "$HOME/.plasma/plugins/apex/orca" --approve FINGERPRINT
```

After that, a later version of Apex runs without a new question, as long as it does not ask for more access. If it does, it runs only after you have approved it again.

To take the panel out again:

```sh
orca plugin dev unload local.apex-session
```

### Load it without Plasma

Claude Code keeps the plugin in a folder of its own. Ask the agent in your project to run this:

```sh
apex path orca/orca-plugin.json
```

It prints the full path of a file. The folder you need is that path without the file name at the end and without the slash before it, so it ends in `orca`. Put it in place of `FOLDER`, in your own terminal:

```sh
orca plugin dev load "FOLDER"
```

Then go on as above, with the same folder and the fingerprint. If the panel is gone after an update of Apex, ask for the path again, because the folder may have changed.

### What the top shows

The project, the version, and the phase, with a bar for how far it is. Below stand the stage and the part, how many agents run, how many need you, and what the phase has cost so far.

### The four views

- **Wave** shows the agents of the newest run with their role, model, and cost. While one is at work, you also see for how long and the last thing it did. An agent is Working, Needs you, Starting, Done, or Failed, and a failed one says why. Press one to go to its terminal.
- **Plan** shows the stages the phase has behind and before it, its parts, its branch, and the other phases of the same version.
- **PRs** shows the open pull requests of the phase with their severity, the `Review gate`, and the checks, and says in one sentence what each one waits for.
- **Activity** shows what happened, the newest first: stages, test runs, tries, runs that started and ended, and agents that started.

The panel follows your workspace. In the main folder of a project with several open phases it cannot know which one you mean, so it lists them; open the folder of a phase to follow it.

### The buttons on a pull request

| Button | What it does |
|---|---|
| Open | Opens the pull request on GitHub |
| Re-check | Lets the `Review gate` decide again |
| Arm | Turns on GitHub's automatic merge |
| Merge | Merges it, after you press a second time |

Arm and Merge appear only when they can work. Merge is there once the checks have passed, the review is on record, and the pull request waits for you. When the gate holds it for you, for example because it is critical, the second press says "Confirm merge (admin)": it then uses your rights as an admin of the repository. If the pull request changed since the panel drew it, the button does nothing and tells you to look again.

### Keys

| Key | What it does |
|---|---|
| `1` to `4`, or `h` and `l` | Change the view |
| `j` and `k` | Move through the agents in Wave |
| Enter | Open the terminal of the chosen agent |

The panel reads again every 5 seconds. Cost and pull requests take longer to read and follow every 30 seconds.

## When an agent stands still

You do not have to look for a stuck agent. The program tells your chat, once for each case:

- **An agent has a question.** Your session answers it, or asks you when only you can decide.
- **An agent waits for something a person must do,** such as confirming a prompt. Do it in the agent's tab.
- **An agent has reached the usage limit of its subscription.** Orca reports it. The agent waits for the limit to be lifted.
- **An agent has done nothing for 15 minutes.** This is a note, no more. A long test run looks the same. Your session can look at the agent and stop it if it hangs.

A note does not stop the agent, and it does not give it more time. A builder has 90 minutes. When they are over, it is stopped and the run fails. The clock stands still while a question of the agent is open. When you pause a run and go on later, it starts again from zero.

There is one exception. When the second reviewer, who comes from another model maker, reaches its usage limit, it is stopped at once and a Claude model takes over.

If the run failed because of a usage limit, wait until the limit is lifted, then tell your session that you want to go on and start `/apex:execute` again. Tasks that were already joined are not built again.

Without an Orca chat, there is nobody the program can write to; see [How agents build it](/docs/how-agents-build-it/).

## What it costs

A phase starts many agents: a few that read, one that plans, one or two that check, one for each task, and the reviewers. You can see what they used. Ask the agent to run this in the project:

```sh
apex wave cost --phase .apex/milestones/v1/phases/01-customer-address
```

It answers in up to seven lines that begin with `cost:`, and the final review ends with the same lines. They hold:

- the total, and the time since the phase began, with all the time it waited for you
- your own chat, and the agents it started itself
- each run with its duration
- the agents by role: builders, repairs, reviewers, and so on
- the readers in Antigravity, which are counted but have no price
- how often a Claude model had to stand in for the second reviewer

The amounts are not a bill. Apex reads the recorded sessions on your computer and works out what they would cost at the list price of the Claude API. With a subscription you pay your subscription; the figure then tells you which part of the work was the big one. A role whose recording is missing says `NOT RUN, NOT ARMED`, which means that it could not be read, and it is never shown as zero.

Before anything was built there is nothing to add up, and the command says `no run of [...]`.

### Spend less

- Choose the smallest size that fits. A change you can say in a sentence needs no phase, and a small plan skips one check; see [Planning with you](/docs/planning-with-you/).
- Change the model of a role in [Settings](/docs/settings/). The planner is set to Opus and the other Claude roles to Sonnet. The reviewers of the finished change still run on Opus then, because nobody reviews with the model that built the code.
- Lower `rounds`, the number of new tries, if you would rather decide earlier yourself.
- Keep small corrections together before the final review, because every push after it needs a new look.

`limits` sets how many agents work at once. A phase needs the same agents either way, so this is not a way to need fewer of them.
