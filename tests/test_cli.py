"""bin/apex: the table routes, the listing reads the table, a broken neighbour breaks nothing.

Runs a copy of bin/apex and lib/apex/ in a temp dir with its own routes.py and four commands of its own: probe (returns the exit code
it is given), boom (raises when imported), two-words (`apex two-words`, a dash on the command line) and `thing new` (an object and a
verb). lib/apex/routes.py holds the real table; this file is about the dispatcher, and at its end about `apex linear`, a command that
is gone, asked of the real one.

Controls seen red, each on a copy of bin/apex changed in one place:
  - a dispatcher that imports every command module of the table before running the one asked for (6 failed):
      FAIL: apex probe: exit code: got 1, want 0
      FAIL: apex probe: it ran with its arguments
      FAIL: apex probe: no import error: got 'Traceback (most recent call last): ... RuntimeError: boom was imported'
  - a listing that imports each module of the table instead of reading it (22 failed):
      FAIL: apex no argument: exit code: got 1, want 0
      FAIL: apex no argument: lists boom although it cannot be imported: usage: apex <object> [<verb>] [args] ...
  - a dispatcher that imports the module named on the command line without asking the table (13 failed):
      FAIL: apex thing new x: the handler's own words come first: thing ran: new x
      FAIL: apex nosuch: unknown command exits 2: got 1, want 2
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

s = helpers.Suite()
work = helpers.mkdtemp("apex-cli-")
os.makedirs(os.path.join(work, "bin"))
shutil.copy(os.path.join(helpers.ROOT, "bin", "apex"), os.path.join(work, "bin", "apex"))
shutil.copytree(os.path.join(helpers.ROOT, "lib", "apex"), os.path.join(work, "lib", "apex"),
                ignore=shutil.ignore_patterns("__pycache__"))
commands = os.path.join(work, "lib", "apex", "commands")
for f in os.listdir(commands):  # the toy world has only the commands of its own table
    if f.endswith(".py") and f != "__init__.py":
        os.remove(os.path.join(commands, f))
helpers.write(commands, "probe.py", '"""Answer, and exit with the code given."""\nimport sys\n\n\n'
              'def main(argv):\n    print("probe ran: " + " ".join(argv))\n    return int(argv[0]) if argv and argv[0].isdigit() else 0\n')
helpers.write(commands, "boom.py", '"""Fail as soon as it is imported."""\nraise RuntimeError("boom was imported")\n')
helpers.write(commands, "two_words.py", '"""Two words, one dash."""\n\n\ndef main(argv):\n    print("two-words ran")\n    return 0\n')
helpers.write(commands, "thing.py", '"""An object with a verb."""\n\n\ndef main(argv):\n    print("thing ran: " + " ".join(argv))\n    return 0\n')
helpers.write(commands, "_private.py", '"""Not a command."""\n')
# The toy table: the same functions bin/apex calls on the real one (table, objects, refusal, route), with four rows of its own.
helpers.write(os.path.join(work, "lib", "apex"), "routes.py", """about_plans = lambda module, argv: False
ROWS = [
    ("probe", None, "probe", [], "answer, and exit with the code given"),
    ("boom", None, "boom", [], "fail as soon as it is imported"),
    ("two-words", None, "two_words", [], "two words, one dash"),
    ("thing new", "thing make", "thing", ["make"], "an object with a verb"),
]


def table():
    new = {tuple(r[0].split()): r for r in ROWS}
    return new, {tuple(r[1].split()): r[0] for r in ROWS if r[1]}


def objects():
    out = {}
    for r in ROWS:
        out.setdefault(r[0].split()[0], []).append(r)
    return out


def refusal(argv):
    return None


def route(argv):
    new, _ = table()
    obj, rest = argv[0], list(argv[1:])
    if (obj,) in new:
        return new[(obj,)][2], new[(obj,)][3] + rest
    if rest and (obj, rest[0]) in new:
        return new[(obj, rest[0])][2], new[(obj, rest[0])][3] + rest[1:]
    return ("verb?", obj) if any(len(k) > 1 and k[0] == obj for k in new) else None
""")


def run(*args):
    return subprocess.run([sys.executable, os.path.join(work, "bin", "apex")] + list(args), cwd=work,
                          env=helpers.clean_env(), capture_output=True, text=True)


r = run("probe", "a", "b")
s.eq("apex probe: exit code", r.returncode, 0)
s.ok("apex probe: it ran with its arguments", "probe ran: a b" in r.stdout, r.stdout)
s.eq("apex probe: no import error", r.stderr.strip(), "")
s.eq("apex probe 3: the command's return value is the exit code", run("probe", "3").returncode, 3)
r = run("two-words")
s.ok("apex two-words: file two_words.py runs as two-words", r.returncode == 0 and "two-words ran" in r.stdout, r.stderr)
r = run("thing", "new", "x")
s.ok("apex thing new x: the handler's own words come first", r.returncode == 0 and "thing ran: make x" in r.stdout, r.stdout + r.stderr)

for label, args in (("no argument", ()), ("help", ("help",))):
    r = run(*args)
    s.eq("apex %s: exit code" % label, r.returncode, 0)
    s.ok("apex %s: lists probe with its help line" % label,
         "apex probe" in r.stdout and "answer, and exit with the code given" in r.stdout, r.stdout)
    s.ok("apex %s: lists boom although it cannot be imported" % label,
         "apex boom" in r.stdout and "fail as soon as it is imported" in r.stdout, r.stdout + r.stderr)
    s.ok("apex %s: lists two-words, not two_words" % label, "apex two-words" in r.stdout and "two_words" not in r.stdout, r.stdout)
    s.ok("apex %s: lists the verb of an object" % label, "apex thing new" in r.stdout, r.stdout)
    s.ok("apex %s: does not list _private" % label, "_private" not in r.stdout, r.stdout)

for name in ("nosuch", "../commands/probe", "probe.py", "_private", "Probe", "two_words"):
    r = run(name)
    s.eq("apex %s: unknown command exits 2" % name, r.returncode, 2)
    s.ok("apex %s: stderr names it and lists the commands" % name, "unknown command: " + name in r.stderr and "apex probe" in r.stderr, r.stderr)

# DTC-432: the suite is no command of a plugin installed in other people's projects. Red before: exit 2 with `apex test: now 'plasma test apex'`,
#   FAIL: apex test is an unknown word like any other: got (2, True), want (2, False)
r = helpers.apex(work, "test")
s.eq("apex test is an unknown word like any other", (r.returncode, "plasma" in r.stderr + r.stdout), (2, False))


def real(*args):
    # no key: a checkout that still has the client must fail on it, not reach the network
    return subprocess.run([sys.executable, os.path.join(helpers.ROOT, "bin", "apex")] + list(args), cwd=work, stdin=subprocess.DEVNULL,
                          env=helpers.clean_env(LINEAR_API_KEY=""), capture_output=True, text=True, encoding="utf-8")


# --- `apex linear` is gone: the bare word and every old verb say in one line where issues are
# Seen red while the client was there:
#   FAIL: apex linear list --label x: one line that says where issues are: LINEAR_API_KEY is not set: plasma puts it in the environment ...
#   FAIL: apex linear create: one line that says where issues are: apex linear create: now 'apex linear new'
for args in ((), ("list", "--label", "x"), ("list", "--waiting"), ("--project", "toy", "list"), ("project", "ensure", "toy"),
             ("new", "--template", "general"), ("comment", "VIT-42", "--kind", "note"), ("label", "VIT-42", "+x"), ("close", "VIT-42"),
             ("waiting",), ("create",), ("--help",)):
    r = real("linear", *args)
    name = " ".join(("apex linear",) + args)
    s.eq("%s: exits 2" % name, r.returncode, 2)
    s.ok("%s: one line that says where issues are" % name,
         len(r.stderr.splitlines()) == 1 and "tracker" in r.stderr and "`gh issue`" in r.stderr, r.stdout + r.stderr)
r = real("--help")
s.ok("the real listing has commands and no linear", "apex wave" in r.stdout and "apex linear" not in r.stdout, r.stdout[:200] + r.stderr)

# --- `apex wave revert` is gone: one line says what undoes a finding now
# Seen red while the verb was there:
#   FAIL: apex wave revert: one line that says `git revert`: usage: apex wave revert --part-dir D --run R --findings IDS
for args in ((), ("--part-dir", "p", "--run", "r", "--findings", "F1")):
    r = real("wave", "revert", *args)
    name = " ".join(("apex wave revert",) + args)
    s.eq("%s: exits 2" % name, r.returncode, 2)
    s.ok("%s: one line that names git's `revert`" % name, len(r.stderr.splitlines()) == 1 and "git's `revert <sha>`" in r.stderr and "Apex-Finding" in r.stderr,
         r.stdout + r.stderr)

s.done()
