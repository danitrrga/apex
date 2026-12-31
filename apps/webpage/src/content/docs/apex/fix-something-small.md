---
title: Fix something small
description: When to use plain Claude or a heal instead of a full phase, and how to run a heal from start to close.
---

Not every change needs a full phase. Pick the size that fits the job:

| Use | For | You type |
|---|---|---|
| Plain Claude | One change you can say in a sentence | The sentence |
| A *heal* | Something broken or untidy | `/apex:heal the total is wrong` |
| A phase | Something new, or where a wrong direction costs hours | `/apex:discuss ...` |

Ask yourself one question: does this fix something that already exists, or add something new? Any new capability that takes more than a sentence, or goes beyond what a repair needs, belongs in a phase. If you are unsure, start a discussion with `/apex:discuss`; after an initial look, Apex recommends a size and lets you pick. Three larger sizes are available for bigger work; see [Planning with you](/docs/planning-with-you/).

## Use plain Claude

1. Say what to fix in the agent's chat:

   ```chat
   the word "adress" on the checkout page is misspelt, correct it
   ```

2. Run your tests and commit as you always do.

Planning and building start only on your word. If your repository uses the review gate on GitHub, this pull request still gets a severity. Only ordinary texts and pictures pass at once; for anything else, ask the session to have another agent with another model than the one that wrote the change review it and post the review record, or the record does not count. See [What the gate lets through](/docs/what-the-gate-lets-through/).

## Open a heal

A heal is for faults, deletions, cleaning up, tests, texts, and small features a repair needs, especially when several related changes belong together or take more than one sitting.

1. Describe what is broken in the chat. If you leave out a description, the session asks what is broken:

   ```text
   /apex:heal the total of the cart is wrong with a discount
   ```

2. The session proposes a short name, `wrong-total`, and waits for your yes.

3. It creates the heal folder. A heal can be the first piece of work in a project:

   ```text
   ~/code/shop/.apex/milestones/v1/heal/01-wrong-total
   ```

4. It writes `plan.md` with what is in scope and what is out, then commits it. Read it to see what will be touched:

   `plan.md`

   ```markdown
   # Heal: 01-wrong-total

   ## Purpose
   The total of the cart ignores the discount when an item is in it twice.

   ## Extent
   - In: src/cart.mjs and its test.
   - Out: how discounts are entered.
   - If it grows past this, stop and say so.
   [...]
   ```

5. The session repairs the problem in the smallest changes that work and keeps `status.md` updated with what is happening, done, and blocked.

6. When you agree it is done, the session writes `Closed:` and the date under the title of `status.md`, with one line on what was done, and directly under that the merged pull requests of the heal. A number alone is of this project's repository, and the line is left out when there is none:

   ```text
   Pull requests: 554, 555, example/other#71
   ```

   Commit and open the pull request as you always do, or ask the session to do it.

7. Ask the agent to run `apex phase list` to see which heals are open:

   ```text
   v1/01-checkout-page  -  open
   v1/heal/01-wrong-total  closed
   ```

## When it grows

If the session finds something else broken outside the subject, such as the discount missing on invoices too, it opens an issue (or writes a line in its report without an issue tracker) and does not repair it without your yes.

If the work turns into something new, such as letting customers combine two discounts, the session stops and says so. With your yes, it creates a phase for that part, or several when it is big.

## What a heal does not have

A heal has no pre-mortem, no stop, no parallel builders, and no review of its own. Read the change yourself, and if your repository uses the GitHub gate, ask for a review as above.

The session writes the code directly and makes no branch for you. A heal needs neither Orca nor GitHub.

An open phase is not touched; running the heal in its own session keeps the two apart. If you give up a heal, the session writes the same `Closed:` line in `status.md` with the reason. To continue later, ask a new session to carry on with that folder, and `status.md` tells it where the work stands.
