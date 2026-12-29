"""What test_plan.py and test_plan_form.py share: the valid base plan, the text of a frontmatter and `apex plan lint`, run in process."""
import json
import re

import helpers

WORK = helpers.mkdtemp("apex-plan-cwd-")
APEX = helpers.inproc_runner()
COUNT = re.compile(r"checked (\d+) plan file\(s\): (\d+) tasks, (\d+) waves, (\d+) parts; (\d+) errors, (\d+) warnings\Z")
PRE = {"verdict": "ok", "size_tag": "normal", "parts": 1, "round": 1}
POST = {"verdict": "ok", "security_review": False, "round": 1}


def test(run="python3 t.py"):
    return {"run": run, "measures": "the thing", "red": "the old version fails with 'x'"}


def base():
    return {
        "size": {"tag": "normal", "parts": 1, "agents": 2},
        "criteria": [{"id": "C1", "text": "it works", "measure": "t.py exits 0"},
                     {"id": "C2", "text": "it is fast", "measure": "time t.py"}],
        "tasks": [
            {"id": "T1", "part": 1, "type": "feature", "wave": 1, "files": ["a.py"], "depends_on": [], "tests": [test()],
             "size": "small", "ui": False},
            {"id": "T2", "part": 1, "type": "bug", "wave": 1, "files": ["b.py"], "depends_on": [], "tests": [test()],
             "size": "small", "ui": False},
            {"id": "T3", "part": 1, "type": "feature", "wave": 2, "files": ["c.py"], "depends_on": ["T1", "T2"], "tests": [test()],
             "size": "small", "ui": False},
        ],
        "not_built": [{"what": "x", "why": "y"}],
        "later": [],
    }


def fm_text(fm):
    return "---\n" + json.dumps(fm, indent=1) + "\n---\n"


def cli(d, *args):
    return APEX(WORK, "plan", "lint", d, *args)
