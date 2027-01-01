---
title: Watch it in Orca
description: Follow agents at work in Orca through their tabs and the sidebar, see what is reported to you, and what a phase costs.
---

While Apex builds, several agents work in parallel, each in its own folder. You do not have to watch them: your chat notifies you whenever something needs your input. When you want to check in, Orca shows everything in two places: the tabs and the sidebar.

The tabs work with no setup. The sidebar is an Orca plugin that you load once.

## The tabs

| Tab | Shows | Close it? |
|---|---|---|
| Your chat | The session you talk to | If you close it, run `/apex:execute` in a new session once the run ends |
| `apex run 01-customer-address` | The build runner, printing one line per step | Do not close before its final line |
| `apex close 01-customer-address` | The final review runner | Do not close before its final line |
| One tab per agent | What that agent reads, edits, and runs | No; the runner closes its work when it finishes |

The `apex run` and `apex close` tabs appear in the phase's row in Orca's sidebar rather than next to your chat. Each agent has its own row below the phase's row, named after the part and task, such as `01-T1`.

### The tab `apex run`

Opens when you run `/apex:execute`. It runs baseline tests on the untouched code, then launches the builders, then tests the merged result. Its final line reports the outcome:

```text
run 01-customer-address-b3cf56c-1 done: the gate passed on 342d70d5
```

That line shows `done`, `failed`, or `needs-owner`, along with the reason. Closing the tab early stops the runner, though nothing is lost: run `/apex:execute` again. Each resumed run opens a fresh tab; the old tabs are inactive and safe to close.

See [How agents build it](/docs/how-agents-build-it/) for what the lines in between mean.

### The tab `apex close`

Opens after the last part to run the whole-phase review. A low-severity change needs no review, so the tab reports that and finishes.

For every other change, the runner first brings the latest `main` from the remote into the phase branch, and re-runs your tests if new commits came in. In a repository without a remote, there is nothing to bring in. Then the reviewers start, each as an agent in its own row:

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

*Parcel* is Apex's term for the whole change together with its severity. `r1` is the first-round reviewer, `r1-sec` is the safety reviewer (included because the plan requested one), `fix-1` is the repair agent, and `r2-recheck` is the fresh reviewer inspecting only the repair. A second reviewer from another model provider is named `r1-review`.

A reviewer has a 60-minute limit, and the verifier that sorts findings has 15 minutes. See [How reviews work](/docs/how-reviews-work/) for what they check.

### The tab of an agent

Open an agent's tab to see what it is doing right now. You need it when an agent prompts for a login or permission, since only you can grant those, and you grant them directly in that tab. Everything else goes through your own chat, which relays your replies.

## The sidebar

The sidebar shows the phase of the workspace you are viewing in one place: its agents, what waits for you and what it costs. A chip in Orca's status bar sums it up and opens it. See [The sidebar in Orca](/docs/the-sidebar/) for what each part tells you and how to load it.

## When an agent stands still

You do not need to hunt for a stuck agent. The runner notifies your chat once for each situation:

- **An agent has a question.** Your session answers it, or asks you if only you can decide.
- **An agent is waiting on a manual action,** such as confirming a prompt. Handle it in that agent's tab.
- **An agent hit its subscription usage limit.** Orca reports it, and the agent waits until the limit is lifted.
- **An agent has been idle for 15 minutes.** This is informational only, since a long test run looks the same. Your session can inspect the agent and stop it if it is actually hung.

A notice neither stops the agent nor extends its time limit. A builder has 90 minutes; once that elapses, it is stopped and the run fails. The timer pauses while an agent's question is open, and resets to zero if you pause a run and resume later.

One exception exists: when the second reviewer from another model provider hits its usage limit, it is stopped immediately and a Claude model takes over.

If a run failed due to a usage limit, wait until the limit is lifted, tell your session you want to continue, and run `/apex:execute` again. Already-merged tasks are not rebuilt.

Without an Orca chat, the runner has nowhere to send these notices; see [How agents build it](/docs/how-agents-build-it/).

## What it costs

A phase starts many agents: a few researchers, a planner, one or two checkers, one builder per task, and reviewers. To see what they used, ask the agent to run this in the project:

```sh
apex wave cost --phase .apex/milestones/v1/phases/01-customer-address
```

It prints up to seven lines starting with `cost:`, and the final review ends with the same summary. Those lines report:

- total cost and elapsed time since the phase began, including all time spent waiting for you
- your own chat session and the agents your chat started itself
- each run and its duration
- agents grouped by role: builders, repairs, reviewers, and so on
- Antigravity readers, which are counted without a dollar figure
- how many times a Claude model stood in for the second reviewer

These amounts are not a bill. Apex reads recorded sessions on your computer and calculates what they would cost at Claude API list prices. On a subscription, you pay your subscription rate, and these figures show where most of the usage went. A role with a missing recording prints `NOT RUN, NOT ARMED` (meaning it could not be read) and is never shown as zero.

Before anything has been built there is nothing to sum, and the command prints `no run of [...]`.

### Spend less

- Pick the smallest size that fits. A change you can state in one sentence needs no phase, and a small plan skips one check; see [Planning with you](/docs/planning-with-you/).
- Adjust role models in [Settings](/docs/settings/). By default the planner uses Opus and other Claude roles use Sonnet; the final reviewers still run on Opus because Apex does not review code with the same model that built it.
- Lower `rounds` (the retry budget) if you would rather decide earlier yourself.
- Batch small corrections before the final review, since every push afterward requires a fresh review.

`limits` controls how many agents run at once; a phase needs the same agents either way, so lowering it does not reduce the number of agents needed.
