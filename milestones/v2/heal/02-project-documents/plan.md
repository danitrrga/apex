# Heal: 02-project-documents

## Purpose
`discuss` starts from `.apex/project.md` and from identity, value and philosophy in `.apex/durable/`, and nothing makes those four documents. A new project starts without what Apex measures all work against (issue 30). The owner chose this on 2026-12-23: "The skill that writes the project documents". The same day: "I really like simplicity, don't over-engineer everything".

## Extent
- In: one skill, `setup-documents`; the line of `discuss` that says the documents are missing and names the skill; the skill's place in the guide and the README's list; its row in the skills test.
- Out: `durable/brand.md` and `durable/design-contract.md` (a design session makes them), the documents of a subproject, a refresh by research agents, any new command or setting, `lib/`.
- If it grows past this, stop and say so.

## Work
One pull request (medium: `skills/`).
1. The skill, from the issue's five steps. The templates that exist are the form of the documents; none is added.
2. The line in `discuss`.
3. The guide's paragraph.
4. The proof: the skill run whole in two toy projects, one empty and one with a README and code. An agent plays the person from `research/trial-answers.md`, written before the skill was. The four documents are then checked against those answers.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- A heal and not a phase: the issue already holds the design, one session holds the work, and the skill is the small feature that fixes a named gap.
- The name is `setup-documents`, from the owner's first version.
- Only the typed command starts it (`disable-model-invocation: true`). The harness then keeps every agent and every other skill from running it; a sentence in the text would only ask them not to.
- Of the first version these stay: reading before asking, the owner's words over an agent's, each fact said once, the templates' headings, and brand and design left out. The research agents, the writer and the two reviewers go: the issue asks for one model and one conversation.
- The person answers a topic before the skill shows what the files say about it. The other order would put the README's words in their mouth.
- A `project.md` that `apex phase new` made and nobody filled in counts as missing.
- The skill needs a git repository, as every `apex` command does. It needs no remote, no GitHub and no team.
