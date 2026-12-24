# Heal: 01-engine-backlog

## Purpose
fwx's engine has a backlog of open issues and a record of 82 wave runs, 46 of which failed or stopped for the owner. This heal finds the root causes behind them and fixes those that still happen, and closes the issues that no longer hold. Owner (2026-12-21): "we need to work autonomously and fix all the issues"; "The technical issues, we can just find the best solution by iteration, by constant repetition, and tries"; agents should "really think about whether something really adds value or not and whether it's aligned with our philosophy and our vision of the entire project".

## Extent
- In: wave run, guard, relay, close, plan lint, executors and fwx's tests and guide: DTC-305, 377, 365, 376, 401, 421, 423, 343, 367, 349, 368, 366, 333, 422, 426, 432, 394, 328; the engine side of DTC-195 and 425; the evidence-only items DTC-299, 307, 308, 310, 334, 335, 338. Each ends as a ready pull request, closed with evidence, or a line on the owner's list.
- Out: the sidebar in Orca (`orca/`, DTC-60, 204, 210, 339, 429); Linear and issue keys (phase v2/20); tags arm, audit.tsv, the after-merge watch, the CI-repair fixer and `fwx walk` (DTC-337, 364, 413); new directions (DTC-58, 129, 151, 184, 203), which get a verdict only.
- If it grows past this, stop and say so.

## Growth
What would grow the system beyond the problem is not done here: it becomes a new phase, or a milestone if it is big enough, and this heal never takes more work for it.

## Assumptions
- The heal lives in fwx's own repository, where the code and its waves are, not in forge's `.apex/`.
- Lane 1 (forge engine) opens two pull requests in this repository: the review gate's tests (from DTC-394) and the process check behind the flaky sysutil test (DTC-385). This heal leaves both alone; the rest of DTC-394 stays here.
