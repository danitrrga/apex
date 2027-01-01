---
title: The sidebar in Orca
description: See in one place which agents work and on what, where something waits for you, what a phase has cost, and how far it is.
---

The sidebar is Apex's view beside your chats in Orca (Orca calls it a panel). The sidebar shows the phase for the workspace you are viewing: who is working, on what, for how long, and at what cost. A compact chip in Orca's status bar summarizes it in one line: the phase, how many agents are working, and whether something waits for you.

Click the chip to open the sidebar. It is an Orca plugin that you [load once](#load-it-once). The picture shows a phase of an invented online shop.

<img src="/apex/sidebar/phase.webp" width="360" height="1088" loading="lazy" alt="The sidebar on the phase Customer address: it waits for you, 6 of 10 agents are done, the price is $17.63, and below are the two parts, the waves, the agents of the open wave, what stands before the merge and what happened.">

## What each part tells you

From top to bottom, as in the picture.

### The top

- The milestone and, where it has more than one phase, a small mark for each of its phases. A click on the mark of another phase at work shows that phase.
- The name of the phase. A click on it opens [the list of phases](#the-list-of-phases).
- One word for how the phase stands, such as Building, Waits for you, Idle or Finished.
- Below the name, the other phases that are at work, with how many agents work in each or whether it waits. A click on one shows it.

### The orchestrator's line

The orchestrator is the chat that leads the phase. Its line says what it is at, or where something waits for you, and since when. A click on it opens the workspace of that chat.

### Agents, price and waves

- How many agents are done, working, waiting or failed, the time so far and the price. A click on the price splits it by kind of work. The price is the public list price, and Gemini's work is not counted.
- One numbered step for each part, when the phase is built in more than one. The small blocks in a step are its agents. A click on a step opens that part.
- A map of the waves of the open part, from left to right. A wave is a group of agents that work side by side. A click on a wave shows its agents.
- The agents of the open wave, with what each does, for how long and at what price. The row of ticks under a working agent is its last five minutes, and the arrow beside its price opens its last tool calls. A click on an agent opens its tab or workspace, or its report once it is done.

### Before the merge

The goals, checks, findings, commits and pull requests, each once there is something to show. A click on the goals lists them. A click on a pull request opens it on GitHub. There are no buttons to arm or merge one.

### What happened

A clock with the agents of the open part as lines, where agents that worked one after another share a line, and the newest events of the phase. A part with very many agents at once has bars in place of the lines.

The sidebar reads again every 5 seconds. When nothing can be read it keeps the last picture and says how old it is. Everything that can be clicked can be reached with Tab and pressed with Enter or space.

## The list of phases

Click the name of the phase to open the list: every milestone with its phases, and the history of the heals. Click a phase to show it, and press Escape to close the list.

<img src="/apex/sidebar/list.webp" width="360" height="790" loading="lazy" alt="The list: the milestones v1 and v2 as cards, a switch between phases and heals, a search field, and the parts of the phase in view followed by the phases at work, open and done.">

- At the top, one card for each milestone. A click shows its phases.
- When the milestone has heals, a switch between **Phases** and **Heals**.
- A search field.
- The parts of the phase in view, then the phases at work, open and done.

## Cards in the chat

When your chat is in Orca, Apex also puts small cards into its replies, so you see how the work stands without opening anything.

<p><picture>
  <source media="(max-width: 640px)" srcset="/apex/sidebar/cards-narrow.webp" width="360" height="389">
  <img src="/apex/sidebar/cards-wide.webp" width="680" height="313" loading="lazy" alt="Three cards: a built part with its waves and the agents of wave 1, a part that has a question, and a pull request that waits for your merge.">
</picture></p>

A card comes:

- when the plan is ready and Apex stops for your yes;
- with a reply during a build, to show the waves that are done;
- when an agent's question goes to you;
- when a part is built, or ready for you to look at;
- when a build failed, or stopped and stays stopped, for example at a usage limit;
- when a pull request is yours to merge, or the pull request of one part is merged and the phase goes on;
- when a phase is finished, or a heal is closed.

Not every reply has one: a card is shown once, and again when there is something new. On a card with waves, a click on a finished wave opens it.

## Load it once

Requires Orca 1.4.291 or later. The panel ships inside Apex's `orca` folder. Without Plasma, see [Load it without Plasma](#load-it-without-plasma) to find the folder; with Plasma, load it from your own terminal with this command:

```sh
orca plugin dev load "$HOME/.plasma/plugins/apex/orca"
```

Nothing runs yet. Orca first prints the permissions you would be granting, which are broad, so read them carefully:

- **The plugin runs its own code on your computer with your account's full rights.** It can do anything your account can do, beyond what the panel displays. Approve it only if you trust Apex the way you trust any other software you install.
- It reads your projects and workspaces, including their names, branches, folders, agent states, and terminals, and receives updates whenever those change.
- It opens and renames workspaces, hides or restores projects in Orca's sidebar, focuses terminals, opens files in Orca, and runs Orca commands.
- It receives notifications whenever an agent calls a tool, such as reading a file or running a command.

The panel also reads pull requests through `gh` with your GitHub login. It changes nothing on GitHub.

Orca prints a fingerprint identifying this plugin and its requested permissions. If you agree, run the command again with that fingerprint:

```sh
orca plugin dev load "$HOME/.plasma/plugins/apex/orca" --approve FINGERPRINT
```

After approval, future Apex updates run without asking again unless the plugin requests additional permissions, in which case it runs only after you approve it again.

To unload the panel:

```sh
orca plugin dev unload local.apex-session
```

### Load it without Plasma

Claude Code stores the plugin in its own folder. Ask the agent in your project to run:

```sh
apex path orca/orca-plugin.json
```

That prints the full path to a file. Strip the file name and the slash before it so the path ends in `orca`, then pass it as `FOLDER` in your own terminal:

```sh
orca plugin dev load "FOLDER"
```

Continue as above using the same folder and fingerprint. If the panel disappears after an Apex update, check the path again because the folder location may have changed.

## T3 Code

A version of the sidebar for T3 Code is planned. It is not there yet.
