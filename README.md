# Apex

[Website](https://apex.danitrrga.com) · [Docs](https://apex.danitrrga.com/docs/)

Apex is the rules that hold the power of your agents: the tightest point of a corner, where you hold the line at speed.

**Run a software project with agents in structured steps: a plan, waves of agents that carry it out in their own worktrees, and the checks that gate every wave and every merge.**

Apex is a plugin for Claude Code, Codex and Antigravity, and a command line, `apex`. It takes a change from a discussion with you
to a merged pull request: a discuss, a freeze, a pre-mortem, a plan, a post-mortem, parallel executors, a review and a
close. Each step leaves a file in your project's `.apex/` folder and a row in an audit log, so a session that dies is picked up from
the files and not from anyone's memory.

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

- One agent asks why it would fail, and another whether it is all true. They tag the effort: small, normal, or big. If it would fail, you talk again.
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

## Why

Agents are fast and they skip things: a test never seen to fail, a review nobody read, a plan for work nobody asked for. Apex
does not ask them to be careful; it puts the deciding steps in commands and the proof in checks.

- **Every deciding step is a command, not the model's judgement.** Whether the work is good is `apex verify`, which runs your checks
  on a clean tree at the exact commit. Which stage may follow which is a table. Which model a role uses is read from a file.
- **A check is seen to fail before it is trusted.** A test is written first and run against the current code. A check that looked
  at nothing fails; one that could not run says `NOT RUN, NOT ARMED`.
- **Whoever checks did not make it.** Reviewers, a verifier and a security reviewer are other agents than the executors, and a
  review gate lets a pull request merge only when the review its changes owe is on record.
- **You are asked only what is yours.** A question is about taste or direction, with the options and what each implies.
- **Every agent gets what its job needs, by path.** Nothing is injected into every agent, and a critic reads files, never the
  author's reasoning.

It is built on ideas from others (pstack, marshal, Every's compound engineering, mattpocock/skills, GSD); each file that took text or
shape from a source names it, and [NOTICE](NOTICE) lists them.

## Use

```
apex discuss --json          # what a session opens with: the configuration, the phases, the models
apex phase new <slug>        # the next phase folder, the session bound to it
apex plan lint <dir>         # the structure of a phase's plan
apex wave run --part-dir <dir> --plane session --branch <phase branch>    # a part, every agent an Orca worker
apex wave close --phase <dir>    # the one review of a phase, its record, labels, post and arm
apex verify                  # your checks, on a clean tree at HEAD
apex tags check --base main  # the severity of what a branch changes, and who must review it
apex --help                  # every command, grouped by object
```

In a session you rarely type these: you start a skill, in words (Codex and Antigravity) or as `/apex:<skill>` (Claude Code):
`discuss`, `premortem` (closes the discussion and runs the checks before any code, then stops for you), `execute`, `heal`,
`recap`, `catch-up`, `gather-context`, `wayfinder`, `setup-documents` (writes the project's purpose, identity, value and philosophy
from a conversation with you; typed only). Every command and every key is in the [agent guide](docs/agent-guide.md).

## Configure

One file, `.claude/apex.json` of the project, with only what you change. A setup tool such as Plasma writes it; by hand:

```json
{ "schema": 1,
  "project": { "checks": ["npm test"], "default_branch": "main" },
  "rounds": 3 }
```

`project.checks` are the commands that gate a wave. The rest, the keys and the worktree setting a first run needs are in the
[agent guide](docs/agent-guide.md).

## Install

With [Plasma](https://github.com/danitrrga/plasma): `plasma plugin add danitrrga/apex`. By hand, with the `claude` command line:

```
claude plugin marketplace add danitrrga/apex
claude plugin install apex@apex
```

In a plain terminal run `python3 <clone>/bin/apex`. Apex needs Python 3.11 or newer and `git`; on Windows also Git for Windows.
`apex wave run` needs the Orca app and its `orca` command line, because every agent of a part is an
Orca worker; discuss, plan and the mortems do not.

## Contributing

Apex is meant to be improved by the people who use it. Read [CONTRIBUTING.md](CONTRIBUTING.md) first, then
[AGENTS.md](AGENTS.md) and the [agent guide](docs/agent-guide.md). Licensed under Apache-2.0, see [LICENSE](LICENSE).
