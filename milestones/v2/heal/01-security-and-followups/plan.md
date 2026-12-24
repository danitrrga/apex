# Heal: 01-security-and-followups

## Purpose
Faults of apex met while its documentation was written, and follow-ups of the review gate. Each one ends as a fix in a ready pull request, an answer with evidence, or a line on a short list of decisions for the owner. Owner (2026-12-23): "go over the issues that we have on GitHub and try to advance as much as possible"; "I really like simplicity, don't over-engineer everything".

## Extent
- In: the tag catalogue; where the documents of a project with a protected default branch are committed; the CI workflow's concurrency group and the pinned commit of the gate, in every guarded repository; issues 46 and 47; the small faults on the documentation's list.
- Out: the pictures of the docs (design); the resume of a run (heal 03-apex-runs); new features.
- If it grows past this, stop and say so.

## Work
1. **Tag catalogue** (critical, a pull request of its own, first).
2. **Small faults**: commands that say or do the wrong thing.
3. **Where documents are committed** with a protected default branch.
4. **CI group and the gate's pin**, after 1 is merged.
5. **Workers**: issues 46 and 47, and the faults in the files of a run, after the pull request of 03-apex-runs is merged.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- Work 3 is for team projects only. The coordinator chose it on 2026-12-23 from three options: `docs_branch` is allowed beside a protected default branch, and a team without it works as before. Nothing changes for apex and plasma themselves until the owner decides. Moving a phase's documents into its branch was not built: it changes how every phase and heal runs.
- For apex and plasma themselves the owner decided on 2026-12-24, passed on by the coordinator: their plans are kept "On a public branch of their own". This heal makes `docs_branch` work without `team`, has the personal-data check run before each push to `apex-docs`, replaces plasma's decision record 0001 and writes the steps. The coordinator reads the documents and publishes them; this heal moves and pushes none.
- A point about security is not described here or in a pull request: the text says only what the code does after the change.
