# Heal: 02-gate-and-security

## Purpose
Open issues about the review gate, the review record, the secrets scan and how apex starts other programs. This heal settles each one: fixed in a small pull request, or answered with evidence. Owner (2026-12-23): "go over the issues that we have on GitHub and try to advance as much as possible"; "I really like simplicity, don't over-engineer everything".

## Extent
- In: how `bin/apex` starts programs; what the secrets scan of the workflows reads, here, in plasma and in its repo kit; what a review record may hold when it is posted; apex#34 (Dependabot as the author of a change); a list of static-analysis findings on plasma, read and given a verdict each.
- Out: every other open issue; the sidebar and any other design; new capabilities.
- If it grows past this, stop and say so.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- One pull request per topic and repository, so the owner can read and decide each alone.
- A private issue is not described here or in a pull request: the text says only what the code does after the change.
- apex runs without plasma, so it calls no plasma command for its own checks.
