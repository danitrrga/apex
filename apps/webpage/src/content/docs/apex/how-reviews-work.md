---
title: How reviews work
description: Who reviews the code after it is built, how findings are checked and repaired, and what you should still read yourself.
---

Whoever wrote the code is blind to its own mistakes. Once all parts are built, reviewers in fresh sessions that did not write the code review the whole change once before merge.

This runs in an Orca tab of its own, `apex close 01-customer-address`; leave it open until its last line. Before the reviewers start, Apex brings the newest `main` from the remote into the branch and runs your tests again if something came in. Without a remote, it starts with the branch as it is. [Watch it in Orca](/docs/watch-it-in-orca/) shows what stands in that tab.

The reviewers get the diff, the plan, and your decisions. They write their reports, and Apex makes a *review record* from them: who read which files, what was found, and what became of it.

## Who looks, in order

| Who | At what | When |
|---|---|---|
| Your tests | The joined work | After each part |
| Agents that use the app | Changed screens | After a part with a screen |
| You | The report, the screen | After a part that asks for it |
| Reviewers | All changed files | Once, at the end |
| A verifier | The findings | More than 3 findings, or any high or critical change |
| A fresh reviewer | The repairs | After each round of repairs |
| GitHub's `Review gate` check | The record | On the pull request, when the repository is set up for it |

## Who reads

How much harm a mistake could do sets the level; see [What the gate lets through](/docs/what-the-gate-lets-through/). Low gets nobody. Medium gets one reviewer, plus a safety reviewer when the plan calls for one. High gets two reviewers from two model makers; critical adds a safety reviewer. In the settings and in Orca this reviewer is called `security-reviewer`.

A change made of nothing but ordinary `.md` files and pictures gets no reviewer; in every other change, reviewers read those files too. Texts that instruct agents, such as `AGENTS.md`, always count as code. A Claude reviewer is another model than the builder when one is available. Every reviewer reads every changed file.

The second maker defaults to `gemini-4-neon` in Antigravity; see [Settings](/docs/settings/). Without Antigravity, a second Claude model stands in, and the record says so.

## What they look for

Reviewers check that the code does what you wanted and meets each plan goal, including callers of changed lines. The safety reviewer checks who may do what, where data goes, secrets, and input. Findings need proof, and "no findings" is valid.

## What becomes of a finding

Findings are rated `high` when what you wanted does not work, `medium` when people will meet it, or `low` for the rest. In a medium change with up to 3 findings, Apex repairs every `high` and `medium` one. With 4 or more, and always in a high or critical change, a *verifier* first sorts each into fix, consider (you decide), note, or dismiss.

`low` findings stay in the report. Each repair is a commit with a test where possible; tests run again, and a fresh reviewer reads only the repair. After at most 3 rounds, it is your turn.

## The walk through screens

Agents use the running app in a browser like a person, told never to send real mail or payment. This needs the `app_run` setting, agent-browser 0.43.0, and Chrome; otherwise the report says it was not done. [Settings](/docs/settings/) shows how to fill in `app_run`.

One agent uses every control like a person in a hurry: empty forms, very long texts, double clicks, the keyboard alone, a lost connection. Another compares each screen with the page you agreed to, when there is one. A third repeats every finding and says whether it is real. What it cannot confirm is not thrown away: it is kept apart and shown to you.

What is confirmed or likely is repaired at once and tried again in the browser. Then you are asked about three groups:

| What you see | What you can answer |
|---|---|
| Each repair, with a picture from before and one from after | Keep it, do it again, or "that was not a defect" |
| Findings that go against something you decided; they were not repaired | Whether your decision still stands |
| Findings that nobody could confirm | Whether you want to do something about them |

"Not a defect" is written into your decisions, so no later walk reports it again. A repair is taken back only when you say so. A fault that is still there after its repair is told to you and not repaired again by itself.

## A note on your components

Some projects have a skill of their own that tells agents which buttons, forms, and other components exist. When a phase with screens made a new component that this skill does not know, the report of the last part may propose one entry for it. It does so only for a component that is meant to be used again, and not for one that goes against a decision of yours. Say yes, and it is added as a correction of that part. Most phases need none, and then the report says `NONE` with the reason.

## Read it yourself

The record is the file `research/close-record.json` in the phase's folder, and with GitHub also a comment on the pull request. The file is not saved with the other documents, so on another computer you find only the comment. Findings stand there without their text; your session tells you open ones about safety in the chat, and you can ask it for the others. A low change has no record.

To see the findings that wait for your decision, ask the agent to run this in your project (`apex` is usually not in your terminal). It sums up what the phase left behind:

```sh
apex wave --part-dir .apex/milestones/v1/phases/01-customer-address --facts
```

```text
part 01-customer-address: done (run 01-customer-address-close-0fadfd1-1), rounds 0/3
gate: pass: evidence 31d7d1775e4b769596060ad50bb6d7094dffeb66 npm test=0
runs: 01-customer-address-dc8e614-1 (review: not run); 01-customer-address-close-0fadfd1-1 (reported 2, fixed 1, consider 1, note 0, dismissed 0)
criteria: 2 checked, 0 not met
consider (1):
  src/address.mjs:3 [low] the name drop is unclear
outside: none
to file: none
not run: none
tried: 1/3: review findings to fix: r1-F1
protected: none
```

| Line | What it tells you |
|---|---|
| `part` | How the newest run ended, and how many new tries were used while building |
| `gate` | Whether your tests passed, and on which commit |
| `runs` | What became of the findings of each run. `review: not run` is right for a run that builds, because the review comes once at the end |
| `criteria` | How many goals of the plan were checked, and each one that is not met |
| `consider` | Findings that are left for you to decide, with file and line |
| `outside`, `to file` | Faults seen outside this work, each with its issue number or `not filed` |
| `not run` | What could not be checked |
| `tried` | Every round of repairs and what it was for, those of the final review too |
| `protected` | Changed files that count as critical |

Long findings are cut short here, and findings that the verifier sorted as note are only counted. Ask your session for the full text of one.

For a phase with parts, name the folder of a part to read about that part. The folder of the phase tells about the final review.

In `shop`, review found that reading returned the stored object so callers could change it; that `medium` finding was repaired, and an unclear name stayed `low`.

## Can you trust it

A review is more than one agent's word and less than proof. Readers are models, the agents' side writes the record, and the gate checks completeness and freshness rather than truth. It cannot catch your wrong decision.

Read critical changes yourself, check "Assumptions" in the report, and ask for "consider" findings. Apex starts no such review for heals or plain Claude work by itself. On a repository with the gate, their pull request still waits for one; see [Fix something small](/docs/fix-something-small/).

Next: [What the gate lets through](/docs/what-the-gate-lets-through/).
