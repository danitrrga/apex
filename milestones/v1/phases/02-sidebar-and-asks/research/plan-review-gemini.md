# A Gemini 4 Neon seat on the plan, round 1

2026-12-31, read-only, blind to the post-mortem. Verdict: NOT READY. The points as it gave them, shortened; line numbers are of the first version of the plans.

1. BLOCKER, 02.5: (a) the plan moves forward by itself after a choice; the settled page does not (`[data-take]` never changes `S12.at`), and `verdict.browser.test.mjs:32` forbids it. (b) `page.cjs` stays, with `options` and `figures` as two lists of an item, while the page draws one figure for each tab: no rule says which figure belongs to which option. (c) On Windows `verdict.browser.test.mjs:17,452-456` looks only for Linux paths of Chrome, prints `NOT RUN, NOT ARMED` and exits 0, which hides C2; `verdict.mutants.mjs:67` fails on that text and changes strings of the old `client.js` and `style.css` (`:10-50`) that the new look removes.
2. BLOCKER, 02.3: the closed clean-up with 33 pieces (`v2/heal/07`) cannot be opened from the page: a click on a heal opens only its pull requests, the other side lists phases only, and a closed heal is not in `active`.
3. BLOCKER, 02.2 and 02.3: rule 4 of `waits-for-you.md` needs a pull request that is the owner's to show, also when the phase is closed. The page draws one pull request without such a mark, and its state says `Finished`. How several pull requests look is not said.
4. SERIOUS, 02.3: the text of the opened price is not on the page. Not named in any task: the list of subphases inside a phase of the list, the groups At work / Open / Done with six rows, the bars of a milestone, the tooltips and the marking of the same agent in both places, the time graph with more than seven lines, its amber tail, the failed mark and the live end, the rows of a wave with more than five and more than eight agents, `Silent` after 15 minutes, the moving glyph, the list of folded waves. To guess: the state of Plan, Review and Merge in a phase without subphases; the words of a stopped orchestrator without a reason; whether a part that gives no answer hides "Waits for you". Not run: `editor.open` takes a file of a workspace, while reports lie under the git folder.
5. SERIOUS, 02.2: `typescript` has no version (`erasableSyntaxOnly` needs 5.8), `orca-ui/build.mjs:13,22` has no loader for `.woff2`, the old `src/` is still in the type check. Not said: the fields of `gh pr list --json`, where `owner_merges` comes from (the text of `Review gate`), whether the reader handles `subprojects/`.
6. SERIOUS, 02.4: the drawn `finished` card has ticks for each agent and "5 of 5 goals met", the command gives only counts and no goals, and goals may not be judged. `stopped` needs a reason and says whether the time is how long it ran or since when it stopped. The title for a phase without subphases. `routes.PLANS` (`routes.py:86`) is not named.
7. SERIOUS, 02.6: `Changes` and the folder are not on the page: where they stand and what happens when they are empty. `DRAIN_S = 1.5` (`omarchy:23`) throws away the first keys of a test.
8. SERIOUS, 02.7: `run.py:601` cuts its text out of the old subject by its length. `<nr>` in `close.py:260` for a phase without subphases.
9. SERIOUS, 02.1: no shared function for files of `data/` exists (`stages.py:22`, `tags.py:38`, `brief.py:26` each build the path). The value `phase` in the note for a subproject.
10. SMALL: "one approval in Orca", while 02.2 and 02.3 change what Orca counts. No task holds the text to Orca.

# Round 2, on the second version

Verdict: READY WITH CHANGES. All ten points of round 1 are closed. New, none for the owner:

1. BLOCKER, 02.5 T1 (`:64`): the design plugin's `fonts/` has no Geist and no `.woff2`. Fix: take the two fonts out of the settled page, as `02.4/plan.md:93` does, or commit the two files with their licence and list them.
2. SERIOUS, 02.3 T2 (`:24`, `:122-123`): it leaves `Phase.tsx`, `Merge.tsx` and `List.tsx` as empty components, and they are not in its `files`. Fix: add them.
3. SMALL, the settled page (`gate11`): a pull request that is the owner's is not drawn when the open subphase has none. Fix: draw it always (02.3 T4, `:142`).
4. SMALL, 02.2 T1 (`:108`): the option for the import of a style sheet is not named. Fix: name it, or add `css.d.ts` to the files.
