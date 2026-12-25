---
title: What Apex is
description: Turn a conversation into a checked plan, tested code, a review, and a pull request with Claude Code.
---

When you ask a coding agent for something larger than a single edit, it can build something other than what you meant, or change more than you asked. It may claim the tests pass when they do not. Nobody else reviews the diff, and by the next day the context is lost.

Apex is a workflow for building software with coding agents, shipped as a plugin for Claude Code. You talk through the work; agents check the idea, plan it, build it, and review it until it lands as a pull request.

<!-- picture: way -->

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

<!-- /picture -->

## What Apex does

- Your decisions are recorded in your own words, and Apex summarizes what it understood before any code is written.
- The tests run on the exact commit.
- The work stays in `.apex/`, so a new session can pick up where you left off.

## A short example

In the web shop `shop`, suppose you want customers to save an address. Start a talk in Claude Code:

```text
/apex:discuss customers can save an address
```

Apex reads the code and asks questions to settle the details: one address or several? Saved by itself, or with a box to tick? You answer.

Close the talk to have the idea checked and planned:

```text
/apex:premortem
```

Agents examine the idea (one asks what happens to old orders when the address is deleted), write a plan, and check it. Apex then stops and shows you all of it.

Once you agree, start the build:

```text
/apex:execute
```

Agents build it, the tests run, and the branch becomes a pull request that gets reviewed and merged. If the repository is set up for it, the pull request merges automatically once the review and required checks pass; the riskiest changes wait for you to merge them.

## Who does not need Apex

Skip Apex for a question, a typo, or a change you can describe in one sentence: ask Claude Code directly. Planning and building start only on your word.

For a bug or a clean-up, use a lighter path called a *heal*; see [Fix something small](/docs/fix-something-small/).

Apex is not proof that the code is right. The reviewers are models too.

## Next steps

You need Claude Code and tests you can run from the command line. Building requires the Orca app, and pull requests require GitHub. You can also talk to Apex from Codex or Antigravity. Apex works with or without [Plasma](https://plasma.danitrrga.com/docs/what-plasma-is/).

Continue to [Install Apex](/docs/install/), then [Your first piece of work](/docs/your-first-piece-of-work/). See [Skills](/docs/skills/) for what each chat command does.
