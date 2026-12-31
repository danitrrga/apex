#!/usr/bin/env python3
"""The door from Python to Node: a command named in routes.TYPESCRIPT runs in src/main.ts, started by src/door.mjs. No command has
moved, so the cases add one, `apex toy echo`, to a copy of the tree. It says back what it was given.

Without a Node of the version src/package.json asks for, the file is NOT RUN, NOT ARMED.

Controls: with the version not asked: FAIL: Node 20: a SyntaxError or its like, want one line that names Node 24.12;
with the arguments joined to one text: FAIL: an empty argument = lost, want kept
"""
import base64
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))

s = helpers.Suite()
with open(os.path.join(helpers.ROOT, "src", "package.json"), encoding="utf-8") as f:
    FLOOR = json.load(f)["engines"]["node"].lstrip(">=")


def version(text):
    return tuple(int(n) for n in text.strip().lstrip("v").split("-")[0].split("."))


NODE = shutil.which("node")
if not NODE:
    s.not_run("no node on PATH; the door needs Node %s or newer" % FLOOR)
found = subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout.strip()
if version(found) < version(FLOOR):
    s.not_run("Node %s is too old; the door needs %s or newer" % (found, FLOOR))

# ---- a copy of the tree with one moved command -----------------------------------------------------------------------
TREE = helpers.mkdtemp("apex-door-")
for part in ("bin", "lib"):
    shutil.copytree(os.path.join(helpers.ROOT, part), os.path.join(TREE, part), ignore=shutil.ignore_patterns("__pycache__"))
os.makedirs(os.path.join(TREE, "src"))
for name in ("package.json", "door.mjs", "main.ts"):
    if os.path.isfile(os.path.join(helpers.ROOT, "src", name)):
        shutil.copy2(os.path.join(helpers.ROOT, "src", name), os.path.join(TREE, "src", name))

with open(os.path.join(TREE, "lib", "apex", "routes.py"), "a", encoding="utf-8") as f:
    f.write('\nROWS.append(("toy echo", None, "toy", ["echo"], "toy"))\nROWS.append(("toy gone", None, "toy", ["gone"], "toy"))\n'
            'globals().setdefault("TYPESCRIPT", set()).update({"toy echo", "toy gone"})\n')  # `toy gone` is not in main.ts

TABLE = "new Map<string, Command>(["
TOY = """['toy echo', async (args) => {
    const ready = process.env['TOY_SAVE'];
    if (ready) {
      // a command with a state to save: it ends a second after it is interrupted, and by itself
      const { writeFileSync } = await import('node:fs');
      return new Promise<number>((resolve) => {
        const never = setTimeout(() => resolve(9), 30000);
        const save = () => setTimeout(() => { clearTimeout(never); process.stdout.write('saved\\n'); resolve(5); }, 1000);
        process.once('SIGINT', save).once('SIGTERM', save);
        writeFileSync(ready, '');
      });
    }
    const read: Buffer[] = [];
    for await (const chunk of process.stdin) read.push(chunk as Buffer);
    process.stdout.write(JSON.stringify({ args, input: Buffer.concat(read).toString('base64') }) + '\\n');
    process.stderr.write('to stderr \\u00f1\\n');
    return Number(process.env['TOY_EXIT'] ?? 0);
  }],"""
main_ts = pathlib.Path(TREE, "src", "main.ts")
text = main_ts.read_text(encoding="utf-8") if main_ts.is_file() else ""
if s.ok("src/main.ts holds the table of the moved commands", TABLE in text):
    main_ts.write_text(text.replace(TABLE, TABLE + TOY), encoding="utf-8")

HOME = helpers.mkdtemp("apex-door-home-")
REPO = helpers.toy_repo()


def apex(*args, path=None, input=b"", **env):
    """The copy's bin/apex in a toy repository, `path` in place of PATH."""
    e = helpers.clean_env(HOME=HOME, USERPROFILE=HOME, **env)
    for name in ("NODE_OPTIONS", "NODE_PATH"):
        if name not in env:
            e.pop(name, None)
    if path is not None:
        e["PATH"] = path
    r = subprocess.run([sys.executable, os.path.join(TREE, "bin", "apex")] + list(args), cwd=REPO, env=e, input=input, capture_output=True)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace").replace("\r\n", "\n")


# ---- what passes unchanged -------------------------------------------------------------------------------------------
ARGS = ["first", "", "a b", 'say "no"', "ends\\", "&|<>^ %PATH% $HOME *", "\u00f1 \u2713", "two\nlines", "--help", "--"]
EVERY_BYTE = bytes(range(256)) + b"\r\n\n"
rc, out, err = apex("toy", "echo", *ARGS, input=EVERY_BYTE)
got = json.loads(out) if rc == 0 and out.startswith("{") else {"args": [], "input": ""}
s.ok("apex toy echo = exit %d, want 0" % rc, rc == 0, err[-600:])
s.ok("an empty argument = %s, want kept" % ("kept" if "" in got["args"] else "lost"), "" in got["args"])
s.eq("the arguments", got["args"], ARGS)
s.eq("standard input", base64.b64decode(got["input"]), EVERY_BYTE)
s.eq("standard output is the command's alone", out.count("\n"), 1)
s.eq("standard error", err, "to stderr \u00f1\n")
for want in (1, 3, 42, 77):
    rc, out, err = apex("toy", "echo", TOY_EXIT=str(want))
    s.ok("exit code = %d, want %d" % (rc, want), rc == want, err[-300:])

rc, out, err = apex("toy", "gone")
s.eq("a word main.ts does not have: exit and the line Python writes", (rc, out, err), (2, "", "apex: unknown command: toy\n"))

# ---- an interrupt: the command ends by itself and its exit code is the door's --------------------------------------
# Seen red: Ctrl-C: the command saved its state and gave its own exit code: got (4294967295, 'saved\n'), want (5, 'saved\n')
# A console event reaches every process of a console, so on Windows the interrupt is sent from a console of its own.
CTRL_C = """import ctypes, os, subprocess, sys, time
kernel = ctypes.windll.kernel32
kernel.SetConsoleCtrlHandler(None, False)  # what the child inherits: Ctrl-C is heard
child = subprocess.Popen(sys.argv[2:], stdin=subprocess.DEVNULL, stdout=sys.stdout, stderr=sys.stderr)
while not os.path.exists(sys.argv[1]) and child.poll() is None:
    time.sleep(0.01)
kernel.SetConsoleCtrlHandler(None, True)  # this process alone goes on
kernel.GenerateConsoleCtrlEvent(0, 0)
sys.exit(child.wait(60))
"""


def interrupted(send):
    """(exit code, standard output) of `apex toy echo` as a command that saves its state, sent `send` once it listens."""
    ready = os.path.join(helpers.mkdtemp("apex-door-ready-"), "ready")
    e = helpers.clean_env(HOME=HOME, USERPROFILE=HOME, TOY_SAVE=ready)
    e.pop("NODE_OPTIONS", None)
    argv = [sys.executable, os.path.join(TREE, "bin", "apex"), "toy", "echo"]
    if os.name == "nt":
        helper = helpers.write(HOME, "ctrl_c.py", CTRL_C)
        r = subprocess.run([sys.executable, helper, ready] + argv, cwd=REPO, env=e, capture_output=True, timeout=90,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        return r.returncode, r.stdout.decode("utf-8", "replace")
    child = subprocess.Popen(argv, cwd=REPO, env=e, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             start_new_session=True)
    while not os.path.exists(ready) and child.poll() is None:
        time.sleep(0.01)
    send(child)
    out = child.communicate(timeout=60)[0]  # to the end of the pipe: a Node left behind still writes to it
    return child.returncode, out.decode("utf-8", "replace")


s.eq("Ctrl-C: the command saved its state and gave its own exit code",
     interrupted(lambda child: os.killpg(child.pid, signal.SIGINT)), (5, "saved\n"))
if os.name == "nt":  # the code of a program that Ctrl-C ended does not fit a signed number of 32 bits
    # Seen red: exit code = 4294967295, want 3221225786
    rc = apex("toy", "echo", TOY_EXIT=str(0xC000013A))[0]
    s.ok("exit code = %d, want %d" % (rc, 0xC000013A), rc == 0xC000013A)
if os.name != "nt":  # Windows has no signal that another process can hear
    s.eq("SIGTERM to the process apex was started as: the command hears it",
         interrupted(lambda child: child.send_signal(signal.SIGTERM)), (5, "saved\n"))

# ---- without a Node that is new enough -------------------------------------------------------------------------------


def one_line(label, got):
    rc, out, err = got
    s.ok("%s, want one line that names Node %s" % (label, FLOOR),
         rc == 1 and not out and len(err.strip().splitlines()) == 1 and "Node %s" % FLOOR in err, "exit %d, %r" % (rc, out + err[-600:]))


bare = helpers.git_tools(helpers.mkdtemp("apex-door-path-"))  # git and the shells, no node
one_line("no Node", apex("toy", "echo", path=bare))
before = apex("model", "planner", "small")
s.ok("apex model planner small = exit %d, want 0" % before[0], before[0] == 0, before[2])
s.eq("apex model planner small without Node: as with it", apex("model", "planner", "small", path=bare), before)

# A Node 20, played by this one: it says it is 20 and does not read TypeScript.
old = helpers.write(HOME, "node20.mjs", "Object.defineProperty(process.versions, 'node', { value: '20.19.0' });\n")
one_line("Node 20: a SyntaxError or its like",
         apex("toy", "echo", NODE_OPTIONS="--no-experimental-strip-types --import=%s" % pathlib.Path(old).as_uri()))

helpers.cleanup()
s.done()
