<!-- referent: pstack plugins/pstack/skills/poteto-mode/playbooks/orchestrate.md @36885ea (lines 40-53: its fields in their order; the TIMEBOX clause "on expiry, return partial findings and stop rather than run on" word for word; "paths it may not" in SCOPE). Differs: no FORBIDDEN and no REPORT, which are the same for every task and so are said once, in agents/executor.md; markdown headings, because `fwx wave new` fills the slots and its test reads the fields back; STANDING is a path, since the agent definition is the agent's own prompt. -->
<!-- Everything above the first heading is dropped when a brief is written. A `$name` is a slot `lib/fwx/execute/brief.py` fills; a missing or an unused slot fails the test. -->
# Brief: $heading

## GOAL
$goal

## SCOPE
You may write these files, in your own worktree (your starting directory):
$files
The files of the tasks beside yours, which you may not write: $may_not
Run: $run
Trailers of every commit:
$trailers
Scratch folder: `fwx scratch new $run $unit`

## CONTEXT
$context

## ACCEPTANCE
$acceptance

## VERIFY
$verify

## TIMEBOX
$minutes minutes: a guide, since nothing cuts an agent off; on expiry, return partial findings and stop rather than run on: commit what is sound, report `failed` with the reason `timebox`.

## STANDING
Your standing orders are your agent definition, $standing; they hold beside everything above.
