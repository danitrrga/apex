#!/usr/bin/env python3
"""The TypeScript in src/ is checked by the same list of tests as the rest: its types, its tests through src/test/run.ts, and that runner
itself, on toy folders, since `node --test` counts an empty folder and a file without a test as passed.

Without a Node of the version src/package.json asks for, the file is NOT RUN, NOT ARMED. Without typescript installed only the types are;
the CI job `TypeScript` installs it and is the proof.

Control, with run.ts handing the files to `node --test` and not counting: FAIL: an empty folder = exit 0, want 1
Control, with no limit for a test in run.ts: FAIL: a test that never ends = exit none, stopped after 480 s, want 1
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

SRC = os.path.join(helpers.ROOT, "src")
# for one call of Node, the whole suite too: under the ten minutes the Windows job has in all
LIMIT_S = 480
s = helpers.Suite()
sys.stdout.reconfigure(errors="backslashreplace")  # Node's output holds characters the Windows console's code page lacks

NODE = shutil.which("node")
with open(os.path.join(SRC, "package.json"), encoding="utf-8") as f:
    FLOOR = json.load(f)["engines"]["node"].lstrip(">=")


def version(text):
    return tuple(int(n) for n in text.strip().lstrip("v").split("-")[0].split("."))


def node(cwd, *args, **env):
    e = helpers.clean_env(**env)
    for name in ("NODE_OPTIONS", "NODE_TEST_CONTEXT", "NODE_PATH"):
        e.pop(name, None)
    if "APEX_TS_PROOF" not in env:
        e.pop("APEX_TS_PROOF", None)
    # into a file and not a pipe: after the limit, what the command started may still hold a pipe open
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as out:
        try:
            code = subprocess.run([NODE] + list(args), cwd=cwd, env=e, stdout=out, stderr=out, stdin=subprocess.DEVNULL,
                                  timeout=LIMIT_S).returncode
        except subprocess.TimeoutExpired:
            code = "none, stopped after %d s" % LIMIT_S
        out.seek(0)
        return code, out.read()


if not NODE:
    s.not_run("no node on PATH; src/ needs Node %s or newer" % FLOOR)
found = subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout
if version(found) < version(FLOOR):
    s.not_run("Node %s is too old; src/ needs %s or newer" % (found.strip(), FLOOR))


def toy(files):
    """A copy of the runner over a toy test folder holding `files` ({path under test/: text})."""
    d = helpers.mkdtemp("apex-ts-")
    os.makedirs(os.path.join(d, "test"))
    shutil.copy2(os.path.join(SRC, "package.json"), d)
    shutil.copy2(os.path.join(SRC, "test", "run.ts"), os.path.join(d, "test"))
    for rel, text in files.items():
        helpers.write(d, "test/" + rel, text)
    return d


PASSES = "import { test } from 'node:test';\ntest('a', () => {});\n"
FAILS = "import { test } from 'node:test';\ntest('a', () => { throw new Error('toy boom'); });\n"
NEVER = "import { test } from 'node:test';\ntest('never ends', () => new Promise(() => setInterval(() => {}, 100)));\n"
SKIPS = "import { test } from 'node:test';\ntest('a', { skip: 'no toytool' }, () => {});\n"


def case(label, files, want, *names, says=(), **env):
    rc, out = node(toy(files), "test/run.ts", *names, **env)
    s.ok("%s = exit %s, want %d" % (label, rc, want), rc == want, out)
    for text in says:
        s.ok("%s: the output says %r" % (label, text), text in out, out)


case("an empty folder", {}, 1)
case("a file without a test", {"a.test.ts": "export const x = 1;\n"}, 1, says=("a.test.ts",))
case("a file without a test beside one with a test", {"a.test.ts": "export {};\n", "b.test.ts": PASSES}, 1, says=("a.test.ts",))
case("an empty suite", {"a.test.ts": "import { describe } from 'node:test';\ndescribe('a', () => {});\n"}, 1)
case("one test that passes", {"a.test.ts": PASSES}, 0, says=("ran 1 TypeScript test",))
case("one test that fails", {"a.test.ts": FAILS}, 1, says=("toy boom",))
case("a test that never ends", {"a.test.ts": NEVER, "b.test.ts": PASSES}, 1, says=("never ends", "timed out"), APEX_TS_TIMEOUT_MS="2000")
case("a file that cannot be loaded", {"a.test.ts": "import './gone.ts';\n", "b.test.ts": PASSES}, 1)
case("a folder by its name", {"system/a.test.ts": PASSES, "b.test.ts": FAILS}, 0, "system", says=("ran 1 TypeScript test",))
case("a file by its name", {"system/a.test.ts": PASSES, "b.test.ts": FAILS}, 0, "a", says=("ran 1 TypeScript test",))
case("a name that no test has", {"a.test.ts": PASSES}, 1, "nothing")
case("a test that needs a program", {"a.test.ts": PASSES, "b.test.ts": SKIPS}, 0, says=("NOT RUN, NOT ARMED", "no toytool"))
case("the same gap where all must run", {"a.test.ts": PASSES, "b.test.ts": SKIPS}, 1, APEX_TS_PROOF="1")

tsc = os.path.join(SRC, "node_modules", "typescript", "bin", "tsc")
if os.path.isfile(tsc):
    rc, out = node(SRC, tsc, "-p", ".")
    s.ok("the types of src/ = exit %s, want 0" % rc, rc == 0, out)
else:
    helpers.not_run_case("the types of src/", "typescript is not installed (npm ci in src/)")

rc, out = node(helpers.ROOT, os.path.join(SRC, "test", "run.ts"))
print(out.rstrip())
s.ok("the tests of src/ = exit %s, want 0" % rc, rc == 0)

s.done()
