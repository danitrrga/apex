---
title: What the gate lets through
description: Why a pull request waits on GitHub's Review gate, how severity is chosen, and when GitHub merges versus when you do.
---

`Review gate` is a GitHub check that decides how much harm a mistake in a pull request could do, called its *severity*. It checks what review that level requires and whether that review is on record.

The gate reads the changed files and the review record posted as a comment on the pull request. Its rules come from the default branch, so a pull request cannot loosen them for itself.

This check runs only when your repository is set up for it; see [Protect a repository](https://plasma.danitrrga.com/docs/protect-a-repository/) or [Use Apex without Plasma](/docs/use-it-without-plasma/). Without it, Apex still runs reviews and you merge yourself.

## What each level asks, and who merges

| Severity | Review on record | Who merges |
|---|---|---|
| low | None | GitHub |
| medium | One reader in another session and another model than the author | GitHub |
| high | Two readers from two makers, or Opus and Sonnet with the reason written down | GitHub |
| critical | As high, and one of the readers checks safety; in a phase that is a third reader | You |

Every reader must have read every changed file, except a reader who only re-checks repairs, with no serious finding left open. In a phase, your session handles all of this; see [How reviews work](/docs/how-reviews-work/).

Below critical, nothing merges until `Review gate` and the required tests pass. GitHub then merges the pull request because the session turned on automatic merge. Lower levels can also wait for you through a label or `.github/tags.json`, as described below. You merge critical pull requests yourself on GitHub using your admin rights while the check still waits for you.

## Which level your change gets

The gate looks up each changed file in a list and picks the highest severity for the whole pull request. Any file that no rule names is `medium`, except a file that your project's checks run or read (such as `scripts/check.py` when a check runs `python3 scripts/check.py`), which is `critical`. The list matches folder and file names rather than what the code does.

| Changed | Severity |
|---|---|
| `README.md`, `docs/logo.png` | low |
| `src/address.mjs`, its test, `Dockerfile` | medium |
| `src/auth/login.ts`, `src/payments/charge.ts`, `db/migrations/1.sql` | critical |
| Anything in a folder `billing/` or `permissions/`, and in `drizzle/` at the top of the project | critical |
| `package.json`, a lock file such as `package-lock.json` or `Cargo.lock`, `requirements.txt` | critical |
| `vercel.json` at the top of the project | critical |
| `.github/workflows/ci.yml`, `.claude/apex.json`, `.claude/settings.json`, `.env.example` | critical |

A tool's config file also counts as critical when `checks` names that tool. With `"checks": ["eslint ."]`, for example, `eslint.config.js` is critical because editing it could disable the check.

With `"checks": ["npm run lint"]`, that same file stays `medium`, even if the script runs `eslint`. The gate inspects the command string in `checks` and does not trace into `package.json`. To protect the config file anyway, invoke the tool directly in `checks` or add the file to your own list below.

To check your branch before GitHub does, ask the agent to run:

```sh
apex tags check
```

```text
medium []: src/address.mjs matches no tag
```

## Your own list

Your repository's list sits in `.github/tags.json` on the default branch. Running `plasma guard shop --apply` opens a pull request that brings Apex's list with your protected paths added, which counts once you merge it; a list already there is kept. Your file replaces Apex's list, so keep the full copy and add your rules under its `tags` section.

The gate's own files, workflows, agent settings, keys, and protected folders stay critical whatever the file says. The `high` level is available for your own rules:

```json
"area:checkout": { "floor": "high", "paths": ["src/checkout.mjs"], "description": "where people pay" }
```

Once that rule is on the default branch, `apex tags check` prints this when `src/checkout.mjs` changes:

```text
high [area:checkout]: src/checkout.mjs is area:checkout
```

Setting `"owner_merges": "high"` in `.github/tags.json` makes you merge high pull requests too, and for a default branch listed under your `production.branches` setting, Plasma writes `"owner_merges": "medium"`.

## What the check says

| `Review gate` | What to do |
|---|---|
| green: `low [area:docs]: CI alone` | Nothing |
| green: `medium []: review record valid at 31d7d17` | Nothing |
| waits: `medium []: no review record` | Ask the session to close the phase; without a phase, ask it to have the change reviewed and post the record, see [Fix something small](/docs/fix-something-small/) |
| waits: `medium []: stale: the record is for aaaaaaa, the head is bbbbbbb` | Something was pushed after review; have it reviewed again |
| waits: `medium []: reviewer 1 (opus) did not read src/order.mjs` | Have it reviewed again |
| waits: `medium []: finding F1: an open blocker (no disposition)` | Repair the finding |
| waits: `critical [area:gate]: review record valid at [...]; owner merges` | Read the change and merge it on GitHub |
| red: `the gate could not decide: [...]` | The words after the colon say why: often a broken `.github/tags.json`, or run the check again when GitHub did not answer |
| No check at all | The pull request does not go into the default branch, or the repository is not set up; see [Protect a repository](https://plasma.danitrrga.com/docs/protect-a-repository/) |

A critical pull request never turns green. That is expected, because it waits for you.

## Labels, pushes, and approvals

Closing a phase applies a severity label such as `sev:medium` plus a label for each matched rule, such as `area:gate`. A label can only raise the severity. Adding the `review` label makes that pull request wait for you to merge. Because a review record covers a single commit, batch small corrections before pushing. GitHub's "Approve" button does not count for the gate; the gate checks only the review record.

## The two comments from Apex

Apex posts two comments on a pull request under your GitHub account.

The first is the review record read by the gate. Do not edit or delete it, because the gate re-evaluates whenever a comment changes.

The second gives a human-readable status summary. Once the final review enables auto-merge, your session waits for the merge in the background and posts this comment, or updates the existing one, when the wait finishes. The first line states the current status:

| First line | What to do |
|---|---|
| "Merged." | Nothing; this is the normal outcome |
| "Waiting: auto-merge is armed." | Nothing; GitHub merges once all checks pass |
| "Waiting." | Something is still pending and auto-merge is off; check what is listed below that line |
| "Owner merges." | Your turn to merge |
| "A required check is failing: [...]" | Have the named check fixed |
| "The Review gate failed." | Read the reason on the next line |
| "This PR conflicts with its base branch." | Ask the session to update the branch |
| "Closed without merging." | Nothing, unless you reopen it |

Below that line are the severity, anything still pending, and a table of all checks. Because the comment reflects the last wait, it can become stale. A critical pull request usually has no status comment, since the session does not wait and instead tells you in chat that it is your turn. To generate or refresh the comment manually, ask the agent to run `apex pr wait 12`; while the outcome is still pending, that wait can take up to 25 minutes.

## Pull requests from Dependabot

Dependabot is GitHub's bot for proposing dependency updates. Because its pull requests edit lock files or workflows, nearly all of them are rated critical: they never auto-merge, and you merge them yourself. The gate still requires a review for each one. When your session reviews a Dependabot pull request, it records `dependabot` as the author, and the gate verifies that against GitHub.

## All green and it does not merge

Ask the agent to check the pull request and see what is missing:

```sh
apex pr status 12
```

```text
PR #12 open; checks 1/1; Review gate success: medium []: review record valid at 31d7d17; auto-merge off; head 31d7d1775e4b769596060ad50bb6d7094dffeb66
```

`auto-merge off` means you press merge yourself on GitHub. `checks 0/1` means no required check has passed yet: it is still running, or it failed. If the branch conflicts with `main`, ask the session to update it, which needs a new review.

## Example

In `shop`, a phase changing six files in `src/` and `test/` is `medium`: one reader reviews it and GitHub merges it. The next piece of work adds a postcode library, changing `package.json` and `package-lock.json`, so the whole pull request becomes `critical` and you merge it.
