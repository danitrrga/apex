---
{
  "size": {
    "tag": "small",
    "parts": 1,
    "agents": 1
  },
  "criteria": [
    {
      "id": "C1",
      "text": "The link is set in one place, and every folder it names says the same.",
      "measure": "`python3 tests/test_plugins.py` and `python3 tests/test_bots.py` exit 0 with the cases below. After the owner's group is written, a dry run of `plasma sync --all` names one change for each member, and a second sync names none."
    },
    {
      "id": "C2",
      "text": "Who sets nothing gets the same files as before.",
      "measure": "The dry run of `plasma sync --all` before and after the change is the same byte for byte (`cmp`)."
    }
  ],
  "tasks": [
    {
      "id": "T1",
      "part": 5,
      "type": "feature",
      "wave": 1,
      "files": [
        "plasma/plugins.py",
        "plasma/adapters/claude.py",
        "tests/test_plugins.py",
        "tests/test_bots.py",
        "docs/agent-guide.md"
      ],
      "depends_on": [],
      "tests": [
        {
          "run": "python3 tests/test_plugins.py",
          "measures": "what each project of a group has in its settings file, and that a wrong member is named",
          "red": "on today's code: `shows of shop = None, want [shop, till]`; with a member that is no project passed over: `lines that name the unknown member = 0, want 1`"
        },
        {
          "run": "python3 tests/test_bots.py",
          "measures": "that only the folder the group names gets the file, that it goes with the group, and that a file somebody edited stays",
          "red": "on today's code: `apex.json in bot-a = none, want shows [shop, till]`; without the taking out: `apex.json in bot-a after the group is gone = there, want none`"
        }
      ],
      "size": "normal",
      "ui": false,
      "review": "blocking"
    }
  ],
  "security_review": false,
  "not_built": [
    {
      "what": "A command or a screen for the link",
      "why": "It is set once. A line in the settings file does it."
    },
    {
      "what": "A folder that is neither a project nor a bot's",
      "why": "Nobody has one. The guide says how to write the key by hand."
    }
  ],
  "later": []
}
---

## Goal
One line in the owner's settings says which folders belong together, and Plasma tells each of them.

## Approach
Read `## Rules for every task` in `../plan.md` first. File names here are paths of Plasma's repository; the lead makes a worktree of it and starts the run there, as 02.6 did. What the key does is in `../02.8-folder-link/plan.md`.

**The one place** is the plugin's own table in the stack's `config/plasma.json`:

```json
"plugin_settings": {"apex": {"shows": {"shop": ["shop", "till", "~/bots/helper"]}}}
```

A group has a name, for the reader of the file only, and a list of members: names of projects, and folders of bots. What a member gets is `"shows": [the main checkouts of the group's projects, in the order of the list]`. It is written into its `.claude/<plugin>.json`.

### T1
- `document()` in `plasma/plugins.py` writes `shows` only for a project that is in a group, so every other file stays as it is. The paths are real paths, as `main_checkout` is. It works for any plugin with a settings file, and Plasma's code does not name Apex. `shows` joins `PASSED_ON`.
- **A bot's folder.** A bots file asks for no settings file (`load_for`), and that stays. In `_sync_bots`, a folder that a group of a listed plugin names gets a file with two keys, `schema` and `shows`; every other folder gets none. Written, claimed and taken out as the settings file of a project is (`_write_file`, `_drop_stale`): never through a link, never over a file git tracks, and one that somebody edited stays and is named. Reuse those two; a second way of writing is not wanted.
- **A wrong member is one `!` line** with the group and the word that is wrong: no project of that name, a folder that is no bot's, a project or a folder in two groups, or a value of another shape. The rest of the group is written. A frozen project is shown but not written, as everywhere.
- A project's own `plugin_settings` cannot set `shows`: the same thing would then be said in two places. It is one `!` line too.
- The guide: the key in section 4, one line under "A folder of bots" (which today says that no settings file is written there), and the module text of the two tests where it lists what they look at.

Done when both tests and `python3 tests/test_agent_guide.py` pass and the dry run without a group is the same as before.

**After the merge** the lead writes the group into the owner's stack with a pull request there, which waits for the owner, as every change of the stack does.
