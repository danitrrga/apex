#!/usr/bin/env python3
"""One lock for Python and Node: the lock on the branch of a run (`run.lock_branch`, `cleanup.branch_locked`) and src/system/locks.ts on the
same file exclude each other, and a lock is free as soon as its holder is killed.

Two programs of each language add one to a number 150 times each, under that lock. Then each language holds it while the other asks, and is
killed. Without a Node of the version src/package.json asks for, the file is NOT RUN, NOT ARMED.

Control, on flock/msvcrt locks on the Python side: FAIL: the number after 600 additions = N, want 600 (N well under 600)
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

LIB = os.path.join(helpers.ROOT, "lib")
sys.path.insert(0, LIB)
from apex.execute import cleanup, run  # noqa: E402
from apex.execute.base import WaveError  # noqa: E402

s = helpers.Suite()
sys.stdout.reconfigure(errors="backslashreplace")

NODE = shutil.which("node")
with open(os.path.join(helpers.ROOT, "src", "package.json"), encoding="utf-8") as f:
    FLOOR = json.load(f)["engines"]["node"].lstrip(">=")
if not NODE:
    s.not_run("no node on PATH; src/ needs Node %s or newer" % FLOOR)
found = subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout.strip()
if tuple(int(n) for n in found.lstrip("v").split("-")[0].split(".")) < tuple(int(n) for n in FLOOR.split(".")):
    s.not_run("Node %s is too old; src/ needs %s or newer" % (found, FLOOR))

PROGRAMS, ADDITIONS = 2, 150
repo = helpers.toy_repo()
path = cleanup.lock_path(repo, "phase")
os.makedirs(os.path.dirname(path), exist_ok=True)
tmp = helpers.mkdtemp("apex-lock-both-")
counter = helpers.write(tmp, "counter", "00000000")
LOCKS = pathlib.Path(helpers.ROOT, "src", "system", "locks.ts").as_uri()

PY_HEAD = ("import sys, time\nsys.path.insert(0, %r)\nfrom apex.execute import run\nfrom apex.execute.base import WaveError\n"
           "def take():\n"
           "    deadline = time.monotonic() + 120\n"
           "    while True:\n"
           "        try:\n"
           "            return run.lock_branch(%r, 'phase')\n"
           "        except WaveError:\n"
           "            if time.monotonic() > deadline:\n"
           "                raise\n") % (LIB, repo)
# the number is eight digits written over in place, so a reader never sees a half-written one; the pause lets another program in if it can
PY_ADD = PY_HEAD + ("print('ready', flush=True)\nsys.stdin.readline()\n"
                    "for _ in range(%d):\n"
                    "    lock = take()\n"
                    "    with open(%r, 'r+b') as f:\n"
                    "        n = int(f.read(8))\n"
                    "        time.sleep(0.001)\n"
                    "        f.seek(0)\n"
                    "        f.write(b'%%08d' %% (n + 1))\n"
                    "    lock.close()\n") % (ADDITIONS, counter)

JS_HEAD = ("import { openSync, readSync, writeSync, closeSync } from 'node:fs';\n"
           "import { setTimeout as pause } from 'node:timers/promises';\n"
           "const { hold, isHeld } = await import(%s);\n"
           "const path = %s;\n") % (json.dumps(LOCKS), json.dumps(path))
JS_ADD = JS_HEAD + ("console.log('ready');\n"
                    "await new Promise((go) => process.stdin.once('data', go));\n"
                    "for (let i = 0; i < %d; i++) {\n"
                    "  const lock = await hold(path, 120000);\n"
                    "  const fd = openSync(%s, 'r+');\n"
                    "  const text = Buffer.alloc(8);\n"
                    "  readSync(fd, text, 0, 8, 0);\n"
                    "  await pause(1);\n"
                    "  writeSync(fd, String(Number(text) + 1).padStart(8, '0'), 0);\n"
                    "  closeSync(fd);\n"
                    "  lock.close();\n"
                    "}\n"
                    "process.exit(0);\n") % (ADDITIONS, json.dumps(counter))

env = helpers.clean_env()
for name in ("NODE_OPTIONS", "NODE_PATH"):
    env.pop(name, None)
procs = []


def start(program, code, name):
    """`code` in a new Python or Node; its stderr goes to a file of `tmp` named `name`."""
    if program == NODE:
        argv = [NODE, helpers.write(tmp, name + ".mjs", code)]
    else:
        argv = [sys.executable, "-c", code]
    with open(os.path.join(tmp, name + ".err"), "wb") as err:
        p = subprocess.Popen(argv, env=env, cwd=repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True)
    procs.append(p)
    return p


def errors(name):
    with open(os.path.join(tmp, name + ".err"), encoding="utf-8", errors="replace") as f:
        return f.read()[-600:]


def said(p, name):
    line = p.stdout.readline().strip()
    return line or errors(name)


def additions():
    adders = [("%s%d" % (label, n), program, code) for n in range(PROGRAMS) for label, program, code in (("py", sys.executable, PY_ADD), ("node", NODE, JS_ADD))]
    running = [(name, start(program, code, name)) for name, program, code in adders]
    for name, p in running:
        s.eq("%s: ready" % name, said(p, name), "ready")
    for _, p in running:  # all at once, or the quicker language is done before the other begins
        p.stdin.write("go\n")
        p.stdin.flush()
    for name, p in running:
        s.ok("%s: ends with 0" % name, p.wait(timeout=240) == 0, errors(name))
    with open(counter, encoding="utf-8") as f:
        total = int(f.read())
    want = 2 * PROGRAMS * ADDITIONS
    s.ok("the number after %d additions = %d, want %d" % (want, total, want), total == want)


def python_holds():
    holder = start(sys.executable, PY_HEAD + "lock = take()\nprint('held', flush=True)\nsys.stdin.read()\n", "py-holder")
    s.eq("Python holds: it took the lock", said(holder, "py-holder"), "held")
    asker = start(NODE, JS_HEAD + "console.log(isHeld(path));\n"
                              "await new Promise((go) => process.stdin.once('data', go));\n"
                              "(await hold(path, 30000)).close();\n"
                              "console.log('took');\n"
                              "process.exit(0);\n", "node-asker")
    s.eq("Python holds: Node sees it held", said(asker, "node-asker"), "true")
    holder.kill()
    holder.wait(timeout=30)
    asker.stdin.write("go\n")
    asker.stdin.flush()
    s.eq("Python holder killed: Node takes the lock", said(asker, "node-asker"), "took")
    asker.wait(timeout=30)


def node_holds():
    holder = start(NODE, JS_HEAD + "globalThis.lock = await hold(path, 30000);\nconsole.log('held');\nsetInterval(() => {}, 1000);\n", "node-holder")
    s.eq("Node holds: it took the lock", said(holder, "node-holder"), "held")
    s.eq("Node holds: Python sees it held", cleanup.branch_locked(repo, "phase"), True)
    try:
        run.lock_branch(repo, "phase").close()
        got = "taken"
    except WaveError:
        got = "refused"
    s.eq("Node holds: a run of the branch is refused", got, "refused")
    holder.kill()
    holder.wait(timeout=30)
    deadline = time.monotonic() + 30
    while cleanup.branch_locked(repo, "phase") and time.monotonic() < deadline:
        time.sleep(0.05)
    s.eq("Node holder killed: Python sees it free", cleanup.branch_locked(repo, "phase"), False)
    try:
        run.lock_branch(repo, "phase").close()
        got = "taken"
    except WaveError as e:
        got = str(e)
    s.eq("Node holder killed: a run of the branch takes the lock", got, "taken")


try:
    for case in (additions, python_holds, node_holds):
        try:
            case()
        except Exception as e:
            s.ok("%s raised %s: %s" % (case.__name__, type(e).__name__, e), False)
finally:
    for p in procs:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=30)
s.done()
