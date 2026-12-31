# Apex

<a href="https://apex.danitrrga.com"><img src="apps/webpage/public/apex/share.jpg" alt="Apex. The rules that hold the power of your agents. The platform under your coding agents." width="100%"></a>

[Website](https://apex.danitrrga.com) · [Docs](https://apex.danitrrga.com/docs/) · [Install](#install) · [How it works](#how-it-works) · [The sidebar](#see-your-agents-work)

**Apex is an open source plugin for Claude Code, Codex and Antigravity. It takes a change from the first talk to a pull request.**

Apex is for developers who already use a coding agent and want more than one small edit. Ask an agent for a bigger change and it can build something other than you meant, say it is done when it is not, and leave code nobody else read. Next day, the context is gone. With Apex, you talk first. Agents look for holes in the idea and write a plan. When you say yes, agents build and test it side by side, and other agents review it.

Most agent workflows rely on prompts to steer the model. Apex puts the step order in code and lets your tests decide when work is done. It joins the best setups of other people, with the settings already chosen. You add your test commands.

## See your agents work

Apex has a sidebar for [Orca](https://github.com/stablyai/orca), the app its agents run in. At a glance you see which agents work and on what, where something waits for you, what it has cost and how far the work is. [What each part tells you, and how to load it](https://apex.danitrrga.com/docs/the-sidebar/). A version for T3 Code is planned.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="apps/webpage/public/apex/sidebar/readme-phase-dark.webp">
    <source media="(prefers-color-scheme: light)" srcset="apps/webpage/public/apex/sidebar/readme-phase-light.webp">
    <img src="apps/webpage/public/apex/sidebar/readme-phase-light.webp" width="360" alt="The sidebar on one phase: it waits for you, 6 of 10 agents are done, the price so far is $17.63, and below are the waves and what each agent of the open wave does.">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="apps/webpage/public/apex/sidebar/readme-list-dark.webp">
    <source media="(prefers-color-scheme: light)" srcset="apps/webpage/public/apex/sidebar/readme-list-light.webp">
    <img src="apps/webpage/public/apex/sidebar/readme-list-light.webp" width="360" alt="The list in the sidebar: two milestones, then the parts of one phase and the phases that are at work, open or done, with what they cost.">
  </picture>
</p>

## Install

Install the plugin in Claude Code:

```sh
claude plugin marketplace add danitrrga/apex
claude plugin install apex@apex
```

Add one file to your project and two lines to `.gitignore`. In the file, `checks` are your test commands, `worktree_setup` installs what a fresh copy of your code needs, and `default_branch` is the name of your main branch.

`.claude/apex.json`

```json
{ "schema": 1,
  "project": {
    "checks": ["npm test"],
    "worktree_setup": ["npm ci"],
    "default_branch": "main" } }
```

`.gitignore`

```text
.claude/settings.local.json
.claude/worktrees/
```

Commit `.gitignore` and `.claude/apex.json`, because Apex tests only committed code.

With [Plasma](https://github.com/danitrrga/plasma) (the sister project for shared agent setup), `plasma plugin add danitrrga/apex` adds the plugin, once per computer. Plasma then writes these settings for each project where you turn Apex on, and sets up Codex and Antigravity when they are switched on. [Install Apex](https://apex.danitrrga.com/docs/install/) has the steps.

## Use

Open a new Claude Code session in your project and type three commands in this order:

```text
/apex:discuss customers can save an address
/apex:premortem
/apex:execute
```

- `/apex:discuss` reads your code first, then asks you only about direction and taste.
- `/apex:premortem` has agents attack the idea, write a plan and attack the plan, then stops before any code.
- `/apex:execute` is your yes: the build starts, stops when it needs you, and goes on to a pull request.

For a small bug, `/apex:heal` fixes it in chat. Codex and Antigravity have no `/apex:` commands, so ask for each skill by name. See [Your first piece of work](https://apex.danitrrga.com/docs/your-first-piece-of-work/) for a guided run.

## How it works

The diagram below is tall and starts at the top with what you want to do. Cards with a strong border are where you step in; each card names who runs it. A dashed line is taken only sometimes.

<!-- tree: made by `pnpm readme-tree` in apps/webpage -->
<p align="center"><a href="https://apex.danitrrga.com/docs/what-apex-is/"><picture>
  <source media="(max-width: 900px)" srcset="docs/tree-narrow.svg">
  <img src="docs/tree-wide.svg" alt="A piece of work on its way through Apex, drawn as a tree: talk, check and plan, build, review and merge. The list below says the same steps in words.">
</picture></a></p>

<details>
<summary>The same steps in words</summary>

**What do you want to do?**

- Build something new: `/apex:discuss`. The way below starts there.
- Find out how big it is: `/apex:wayfinder`.
- Fix a bug in the chat: `/apex:heal`.
- See where you left off: `/apex:recap`.
- Find out if old work is still needed: `/apex:catch-up`.

**Talk: `/apex:discuss`**

- Four agents read the project, the code, old decisions, and the history.
- Wayfinder suggests how big it is, and you pick how big to go. Something tiny is just done, and a fix is a heal. The rest is one phase, several phases, or a milestone, phase after phase. A phase is one piece of work, or a few parts.
- For a new screen, an agent draws some versions and you settle on one.
- You answer what is still open. It is saved in `.apex/`, in your words.

**Check and plan: `/apex:premortem`**

- One agent asks why it would fail and tags the effort: small, normal, or big. Another checks whether it is all true. If it would fail, you talk again.
- An agent writes the plan and tags its hidden risks.
- Another agent tries to break the plan. This is skipped when the effort is small.
- You say yes, or send it back. No code is written before this.

**Build: `/apex:execute`**

- A program runs your tests. If they fail now, nothing starts.
- In wave 1, each agent takes one task, in its own copy, and brings back finished code. Then your quick tests run, if you set any.
- Wave 2 starts from what wave 1 brought back, and so on, until the plan is done.
- A program runs every test. If they fail, an agent repairs it. After two tries, it asks you.
- When a screen changed, agents use it like a person and repair what is broken.
- You look at the result, for a screen or if you ask. Then the next part is built.

**Review and merge: by itself, after the build**

- An agent opens the pull request.
- A program sets the risk, from the files it touches and the tags. The risk decides who reviews and who merges. GitHub needs the review gate for it; without the gate, you merge:
  - Low: no review, and GitHub merges.
  - Medium: one reviewer, and GitHub merges.
  - High: two reviewers with different models, and GitHub merges.
  - Critical: two reviewers and one for security, and you merge it yourself.
- Findings are checked, repaired, and reviewed again.

</details>
<!-- /tree -->

## What you get

- **The order is code.** Which step may follow which lives in [data/stages.json](data/stages.json). Any step change outside that table is refused.
- **Your checks decide.** For a bug or feature, an agent writes the test, sees it fail on the old code, then writes the code. `apex verify` runs your commands on committed code and refuses while anything is uncommitted; a check that could not run does not count as passed.
- **Fresh agents review the code.** Whoever made it does not check it: plain docs need no review, normal code gets one reviewer, and risky code gets two different models. Changes in folders named `auth/`, `payments/`, `migrations/` or `.github/` also get a security review and wait for you to merge.
- **It stays in your project.** Your decisions in your words, the plan and the stage of the work are files in `.apex/`. When a session dies, the next one reads them and goes on.
- **You see it in Orca.** Load [the sidebar](https://apex.danitrrga.com/docs/the-sidebar/) once, and it follows the phase of the workspace you are viewing.
- **Plain text you can delete.** Every skill, agent and rule is plain text and code you can read and change. When models get better, delete the rules they no longer need.

## What it needs

- `git`, Python 3.11 or newer, and Claude Code on Linux, macOS or Windows (Windows also needs Git for Windows).
- [Orca](https://github.com/stablyai/orca), an app that runs agents side by side, for the build. Talking and planning in Claude Code work without it; Codex and Antigravity need it from the first talk.
- Tests that run from the command line.
- GitHub and `gh` for pull requests; without them, Apex leaves a finished branch and the merge command. Until you set up the [review gate](https://apex.danitrrga.com/docs/what-the-gate-lets-through/), you merge pull requests yourself.
- Planning, building and reviewing run in Claude Code, and you can pick the agent and model for each role. For risky changes, Gemini in Antigravity joins as a second reviewer, or two Claude models review it if Antigravity cannot run.

## When not to use Apex

For a question, a typo, or a change you can say in one sentence, ask your agent directly. Apex is no proof that the code is right: the reviewers are models too.

## Read on

- [From idea to merge](https://apex.danitrrga.com/docs/from-idea-to-merge/): how a change moves from talk to pull request.
- [Skills](https://apex.danitrrga.com/docs/skills/): every chat command and when to run it.
- [Settings](https://apex.danitrrga.com/docs/settings/): your checks, and the model and agent of each role.
- [When something breaks](https://apex.danitrrga.com/docs/when-something-breaks/): common errors and fixes.
- [docs/agent-guide.md](docs/agent-guide.md): every command and key, for an agent that sets Apex up, repairs it or changes it.

## Contributing

Apex gets better when users send what they fixed. Read [CONTRIBUTING.md](CONTRIBUTING.md) first, then [AGENTS.md](AGENTS.md). Report a security problem [in private](https://github.com/danitrrga/apex/security/advisories/new), not in a public issue.

## Credits

Apex builds on work by others: [pstack](https://github.com/cursor/plugins) by Poteto, [Marshal Factory](https://github.com/ski043/marshal-factory) by Jan Marshal, [Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin) by Every, [Matt Pocock's skills](https://github.com/mattpocock/skills), [GSD](https://github.com/open-gsd/gsd-core), [tstack](https://github.com/t3dotgg/tstack) by Theo Browne, [HumanLayer](https://github.com/humanlayer/humanlayer), and [naive-user](https://github.com/TechGardenCode/naive-user). [NOTICE](NOTICE) lists what came from whom. Licensed under Apache-2.0; see [LICENSE](LICENSE).
