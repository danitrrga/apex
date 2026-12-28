---
title: How reviews work
description: Who reviews the code after it is built, how findings are checked and repaired, and what you should still read yourself.
---

Whoever wrote the code tends to miss their own mistakes. Once all parts are built, reviewers in fresh sessions that did not write the code review the whole change once before merge.

This runs in its own Orca tab, `apex close 01-customer-address`; leave that tab open until it prints its final line. Before reviewers start, Apex updates the branch with the latest `main` from the remote and re-runs your tests if new commits came in. Without a remote, Apex starts from the branch as it stands. See [Watch it in Orca](/docs/watch-it-in-orca/) for what appears in that tab.

Reviewers receive the diff, the plan, and your decisions. From their reports, Apex builds a *review record* showing who read which files, what they found, and what happened to each finding.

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

How much harm a mistake could cause sets the review level; see [What the gate lets through](/docs/what-the-gate-lets-through/). Low requires no reviewer. Medium gets one reviewer, plus a safety reviewer when the plan requests one. High gets two reviewers from two different model providers, and critical adds a safety reviewer (named `security-reviewer` in settings and in Orca).

A change containing only ordinary `.md` files and images gets no reviewer; in any other change, reviewers read those files as well. Agent instruction files such as `AGENTS.md` always count as code. A Claude reviewer uses a different model than the builder when one is available, and every reviewer reads every changed file.

The second provider defaults to `gemini-4-neon-high` in Antigravity; see [Settings](/docs/settings/). Without Antigravity, a second Claude model stands in, and the review record notes that.

## What they look for

Reviewers check that the code does what you wanted and meets each plan goal, including callers of changed lines. The safety reviewer checks who may do what, where data goes, secrets, and input. Findings need proof, and "no findings" is valid.

## What becomes of a finding

Findings are rated `high` when what you wanted does not work, `medium` when people will meet it, or `low` for the rest. In a medium change with up to 3 findings, Apex repairs every `high` and `medium` one. With 4 or more, and always in a high or critical change, a *verifier* first sorts each into fix, consider (you decide), note, or dismiss.

`low` findings stay in the report. Each repair is a commit with a test where possible; tests run again, and a fresh reviewer reads only the repair. After at most 3 rounds, it is your turn.

## The walk through screens

Agents exercise the running app in a browser like a real user, instructed never to send real email or payments. This requires the `app_run` setting, agent-browser 0.43.0, and Chrome; otherwise the report notes that the walk was not run. See [Settings](/docs/settings/) for how to configure `app_run`.

One agent tests every control like an impatient user: empty forms, very long text, double clicks, keyboard-only navigation, and a dropped connection. Another compares each screen against the approved reference page when one exists. A third reproduces every finding to confirm whether it is real. Unconfirmed findings are not discarded; they are set aside and shown to you.

Confirmed or likely defects are fixed right away and re-tested in the browser. You are then asked about three groups:

| What you see | What you can answer |
|---|---|
| Each fix, with before and after screenshots | Keep it, redo it, or mark it "that was not a defect" |
| Findings that conflict with one of your decisions (left unfixed) | Whether your decision still stands |
| Findings that could not be confirmed | Whether you want to act on them |

Marking something "Not a defect" records it in your decisions so later walks do not report it again. A fix is reverted only if you ask. If a defect remains after its fix, Apex reports it to you instead of retrying on its own.

## A note on your components

Some projects keep their own skill listing available buttons, forms, and other components. When a phase with screens introduces a component that skill does not list yet, the final part's report may propose adding one entry for it. Apex proposes an entry only for reusable components, never for one that conflicts with your decisions. Approve it, and Apex adds it as a follow-up correction on that part. Most phases need no addition, in which case the report prints `NONE` with the reason.

## Read it yourself

The review record lives at `research/close-record.json` inside the phase folder and, with GitHub, is also posted as a pull request comment. Because that file is not committed with the other documents, on another computer you see only the pull request comment. In that comment, findings appear without their text; your session reports open safety findings in chat, and you can ask it for the others. A low-severity change has no review record.

To inspect findings waiting for your decision, ask the agent to run this command in your project (`apex` is usually not available in your terminal). It summarizes the state of the phase:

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
| `part` | How the latest run ended, and how many retries were used during the build |
| `gate` | Whether your tests passed, and on which commit |
| `runs` | The outcome of findings from each run. `review: not run` is expected on build runs, since review runs once at the end |
| `criteria` | How many plan goals were checked, plus any that were not met |
| `consider` | Findings left for you to decide on, with file and line |
| `outside`, `to file` | Problems noticed outside this work, each with its issue number or `not filed` |
| `not run` | Checks that could not run |
| `tried` | Every repair round and its reason, including rounds from the final review |
| `protected` | Changed files classified as critical |

Long findings are truncated here, and findings the verifier sorted as notes are only counted. Ask your session for the full text of any finding.

For a phase split into parts, pass a part's folder to inspect that part; pass the phase folder to inspect the final review.

In `shop`, the review caught that reading an address returned the stored object directly so callers could mutate it; that `medium` finding was fixed, while an unclear name stayed `low`.

## Can you trust it

A review is more than one agent's word and less than proof. Readers are models, the agents' side writes the record, and the gate checks completeness and freshness rather than truth. It cannot catch your wrong decision.

Read critical changes yourself, check "Assumptions" in the report, and ask for "consider" findings. Apex starts no such review for heals or plain Claude work by itself. On a repository with the gate, their pull request still waits for one; see [Fix something small](/docs/fix-something-small/).

Next: [What the gate lets through](/docs/what-the-gate-lets-through/).
