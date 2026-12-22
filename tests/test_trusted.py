#!/usr/bin/env python3
"""core.globs and core.trusted: which paths a glob names, and which edits of a PR hand the merge to a person.

Ports marshal's three glob cases (merge-decision-regressions.ts:83-85) and the eleven trusted-edit cases
(evidence-regressions.ts:153-165) with the recipe at `.claude/fwx.json` in place of `.factory/setup.json`, plus what
marshal has not: a case per executor in the data table (Makefile with `make test`, conftest.py with `pytest`, `bin/fwx`
with `python3 bin/fwx test`, and one row each for tox, nox, ruff, mypy, eslint, tsc, vitest, jest), the reading of a
package.json from its patch alone, renames, and a runner that is not in the check.

Seen red before the code existed (lib/fwx/core/globs.py and trusted.py absent; the test stops at the import):
  FAIL: cannot import fwx.core.globs / fwx.core.trusted: cannot import name 'globs' from 'fwx.core' (unknown location)

Controls, each seen red on a copy of the repo with one thing changed (first FAIL line shown):
  - `trusted_edits` that looks at package.json only (the plan's control), as three one-line changes:
      executors off:    FAIL: Makefile edited, check `make test`: one reason naming it: got []
      first-arg paths off: FAIL: bin/fwx edited, check `python3 bin/fwx test`: one reason naming it: got []
      recipe and CI off:   FAIL: the recipe: got []
  - `**` made `[^/]*` (stays in one dir):
      FAIL: ** inside a name spans dirs
  - a leading `**/` made `.*/` (misses the root):
      FAIL: ** spans zero or more dirs
  - a package.json with no patch and no versions passes:
      FAIL: patch only: a missing patch is a handover, not a pass: got []
  - `previous_path` ignored:
      FAIL: a rename out of a trusted file counts through previous_path: got []
  - `used_scripts` does not follow a script into the ones it calls:
      FAIL: a script the used script calls counts: got []
"""
import difflib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
s = helpers.Suite()
try:
    from fwx.core import globs, trusted  # noqa: E402
except ImportError as e:
    print("FAIL: cannot import fwx.core.globs / fwx.core.trusted: %s" % e)
    sys.exit(1)

# ---- globs ---------------------------------------------------------------------------------------------------------

m = globs.matches
s.ok("** spans zero or more dirs", m("db/migrations/001.sql", "**/migrations/**") and m("migrations/1.sql", "**/migrations/**"))
s.ok("a plain name matches at the root only", m("vercel.json", "vercel.json") and not m("apps/vercel.json", "vercel.json"))
s.ok("* stays inside one dir", m("b.ts", "*.ts") and not m("a/b.ts", "*.ts"))
s.ok("? is one character inside one dir", m("a.c", "a.?") and not m("a/c", "a?c") and not m("a.cc", "a.?"))
s.ok("a leading **/ is a whole directory name, not a suffix", not m("xmigrations/1.sql", "**/migrations/**"))
s.ok("** inside a name spans dirs", m("src/a/b/c.py", "src/**.py") and m("src/c.py", "src/**.py"))
s.ok("regex characters are literal", m("a+b(1).txt", "a+b(1).txt") and not m("aab(1)xtxt", "a+b(1).txt") and not m("axb", "a.b"))
s.ok("the glob must cover the whole path", not m("a.ts.bak", "*.ts") and not m("dir/a.ts", "a.ts"))
s.ok("matches_any is any of", globs.matches_any("a.ts", ["x/**", "*.ts"]) and not globs.matches_any("a.py", ["x/**", "*.ts"]))
s.ok("matches_any of nothing is False", globs.matches_any("a.ts", []) is False)

# ---- marshal's eleven cases ----------------------------------------------------------------------------------------

RECIPE = ".claude/fwx.json"


def scripts(**over):
    return dict({"test": "vitest", "lint": "eslint .", "dev": "next dev"}, **over)


def text(sc):
    return json.dumps({"name": "x", "scripts": sc}, indent=2) + "\n"


RECIPE_CHECKS = [{"name": "test", "command": "bun run test"}]


def edits(files, base=None, head=None, checks=RECIPE_CHECKS):
    """marshal's `edits`: base and head are the package.json scripts (None: unreadable)."""
    base = scripts() if base is None else base
    head = scripts() if head is None else head
    return trusted.trusted_edits(files, checks, package_json=(text(base), text(head)))


s.eq("an ordinary change", edits(["src/a.ts"]), [])
r = edits([RECIPE])
s.ok("the recipe", len(r) == 1 and "edits the recipe its checks come from: " + RECIPE in r[0], "got %r" % r)
r = edits([".github/workflows/ci.yml"])
s.ok("a workflow", len(r) == 1 and "edits CI workflows (.github/workflows/ci.yml)" in r[0], "got %r" % r)
s.eq("the script a check runs", edits(["package.json"], scripts(), scripts(test="true")),
     ["The pull request edits the check scripts its checks run: package.json scripts.test."])
s.eq("a script no check uses", edits(["package.json"], scripts(), scripts(dev="vite")), [])
s.eq("a package.json change outside scripts, such as dependencies",
     trusted.trusted_edits(["package.json"], RECIPE_CHECKS, package_json=(
         json.dumps({"scripts": scripts()}), json.dumps({"scripts": scripts(), "dependencies": {"a": "1"}}))), [])
chained = {"test": "bun run unit", "unit": "vitest"}
r = edits(["package.json"], scripts(**chained), scripts(**dict(chained, unit="true")))
s.ok("a script the used script calls counts", len(r) == 1 and "scripts.unit." in r[0], "got %r" % r)
r = edits(["package.json"], scripts(), scripts(lint="true"), checks=None)
s.ok("without a recipe the scripts named like the checks count", len(r) == 1 and "scripts.lint." in r[0], "got %r" % r)
r = trusted.trusted_edits(["package.json"], RECIPE_CHECKS, package_json=(text(scripts()), None))
s.ok("an unreadable head is a handover, not a pass", len(r) == 1 and "couldn't be compared" in r[0], "got %r" % r)
no_build = {"test": "vitest"}
r = edits(["package.json"], no_build, dict(no_build, build="true"), checks=None)
s.ok("without a recipe, a check script the head adds counts", len(r) == 1 and "scripts.build." in r[0], "got %r" % r)
r = edits(["package.json"], scripts(**chained), scripts(**dict(chained, test="bun run unit && bun run extra", extra="true")))
s.ok("a script the head adds and a used script calls counts",
     len(r) == 1 and "package.json scripts.extra, package.json scripts.test." in r[0], "got %r" % r)

# ---- an executor each: the file a check's runner reads -------------------------------------------------------------


def one(files, command):
    return trusted.trusted_edits(files, [{"name": "test", "command": command}])


def names(reasons):
    return " | ".join(reasons)


for files, command, want in (
    (["Makefile"], "make test", "Makefile"),
    (["conftest.py"], "pytest", "conftest.py"),
    (["tests/unit/conftest.py"], "python3 -m pytest -q", "tests/unit/conftest.py"),
    (["bin/fwx"], "python3 bin/fwx test", "bin/fwx"),
    (["scripts/x.sh"], "./scripts/x.sh", "scripts/x.sh"),
    (["scripts/x.sh"], "bash scripts/x.sh --fast", "scripts/x.sh"),
    (["pyproject.toml"], "pytest", "pyproject.toml"),
    (["tox.ini"], "tox -e py", "tox.ini"),
    (["setup.cfg"], "uv run pytest", "setup.cfg"),
    (["pytest.ini"], "pytest", "pytest.ini"),
    (["noxfile.py"], "nox -s tests", "noxfile.py"),
    (["ruff.toml"], "ruff check .", "ruff.toml"),
    (["pyproject.toml"], "ruff check .", "pyproject.toml"),
    (["mypy.ini"], "mypy lib", "mypy.ini"),
    (["eslint.config.mjs"], "npx eslint .", "eslint.config.mjs"),
    (["tsconfig.json"], "tsc --noEmit", "tsconfig.json"),
    (["vitest.config.ts"], "vitest run", "vitest.config.ts"),
    (["jest.config.js"], "jest", "jest.config.js"),
    (["Makefile"], "cd sub && make -C sub test", "Makefile"),
):
    r = one(files, command)
    s.ok("%s edited, check `%s`: one reason naming it" % (files[0], command), len(r) == 1 and want in r[0], "got %r" % r)

# the same file with a check that does not run its runner is an ordinary change
for files, command in (
    (["Makefile"], "pytest"), (["conftest.py"], "make test"), (["bin/fwx"], "python3 bin/other test"),
    (["tox.ini"], "ruff check ."), (["tsconfig.json"], "pytest"), (["scripts/x.sh"], "./scripts/y.sh"),
    (["Makefile"], "echo remake"), (["noxfile.py"], "pytest"),
):
    s.eq("%s edited, check `%s`: nothing" % (files[0], command), one(files, command), [])
s.eq("an absolute path is not the repo's", one(["x/y"], "/usr/bin/x/y test"), [])
s.eq("no checks: only the recipe and CI count", trusted.trusted_edits(["Makefile", "bin/fwx"], []), [])
r = trusted.trusted_edits(["Makefile", ".github/workflows/a.yml", "bin/fwx"], ["make test", "python3 bin/fwx test"])
s.ok("one reason per thing touched, checks given as plain commands", len(r) == 3, "got %r" % r)
r = trusted.trusted_edits([{"path": "src/new.py", "previous_path": "Makefile"}], ["make test"])
s.ok("a rename out of a trusted file counts through previous_path", len(r) == 1 and "Makefile" in r[0], "got %r" % r)
r = trusted.trusted_edits(["./Makefile"], ["make test"])
s.ok("a leading ./ is not a different file", len(r) == 1, "got %r" % r)
# Red on the branch before the fix (commands() stripped the escaped space of `echo ' '` escaped into a dangling backslash, shlex refused it and the split
# fallback missed the `;`): FAIL: an escaped trailing space is read as typed: got []
r = trusted.trusted_edits(["scripts/a.sh"], ["echo hi;./scripts/a.sh && echo \\ "])
s.ok("an escaped trailing space is read as typed", len(r) == 1 and "scripts/a.sh" in r[0], "got %r" % r)
# Red before the fix (`checks or []` turned a falsy non-list into no checks): FAIL: a falsy non-list is refused: got [] (master raised TypeError)
for bad in (False, 0, "", 0.0):
    try:
        got = trusted.trusted_edits(["package.json"], bad)
    except (TypeError, ValueError):
        got = "refused"
    s.eq("a falsy non-list is refused: %r" % (bad,), got if bad != "" else "refused", "refused")
# Fails if trusted._commands is master's own copy again (it kept blanks, unstripped) or strips what it segments:
s.eq("trusted reads the commands as written, minus the blank ones",
     trusted._commands(["  a  ", "", {"command": " b"}, "  "]), ["  a  ", " b"])
s.eq("the gate's commands are the same ones, stripped", trusted.commands(["  a  ", "", {"command": " b"}, "  "]), ["a", "b"])
s.eq("no recipe: the default scripts", trusted._commands(None), ["npm run %s" % n for n in trusted.DEFAULT_CHECKS])
s.eq("segments of a chained command are read one by one",
     len(trusted.trusted_edits(["scripts/b.sh"], ["echo hi && ./scripts/b.sh; true"])), 1)

# ---- package.json read from its patch alone ------------------------------------------------------------------------


def patch(base, head):
    return "".join(difflib.unified_diff(text(base).splitlines(True), text(head).splitlines(True), "a/package.json", "b/package.json"))


def by_patch(base, head, checks=RECIPE_CHECKS, with_patch=True):
    entry = {"path": "package.json"}
    if with_patch:
        entry["patch"] = patch(base, head)
    return trusted.trusted_edits([entry], checks)


r = by_patch(scripts(), scripts(test="true"))
s.ok("patch only: the script a check runs", len(r) == 1 and "scripts.test" in r[0], "got %r" % r)
s.eq("patch only: a script no check uses", by_patch(scripts(), scripts(dev="vite")), [])
r = by_patch(scripts(**chained), scripts(**dict(chained, unit="true")))
s.ok("patch only: a script the visible used script calls", len(r) == 1 and "scripts.unit" in r[0], "got %r" % r)
r = by_patch(scripts(), scripts(), with_patch=False)
s.ok("patch only: a missing patch is a handover, not a pass", len(r) == 1 and "couldn't be compared" in r[0], "got %r" % r)
r = by_patch(scripts(), scripts(lint="true"), checks=None)
s.ok("patch only, no recipe: the scripts named like the checks", len(r) == 1 and "scripts.lint" in r[0], "got %r" % r)
r = by_patch(scripts(), {"dev": "next dev", "lint": "eslint ."})
s.ok("patch only: a removed used script counts", len(r) == 1 and "scripts.test" in r[0], "got %r" % r)

# A changed line is read alone, whatever entries it holds; one that cannot be read is not compared, and so is a handover.


def lines_patch(*lines):
    return [{"path": "package.json", "patch": "\n".join(lines if lines[0].startswith("@@") else ("@@ -1,9 +1,9 @@",) + lines)}]


RUNS_TEST = "The pull request edits the check scripts its checks run: package.json scripts.test."
NOT_COMPARED = "The pull request edits package.json, and its scripts couldn't be compared with the base branch's."
SETUP_NOT_COMPARED = ("The pull request edits package.json, and the install scripts the worktree setup `npm ci` runs couldn't be compared "
                      "with the base branch's.")
for name, lines, want in (
    ("two entries on one line", ['     "a": "1",', '+    "lint": "eslint .", "test": "b"'], [RUNS_TEST]),
    ("the scripts object on one line", ['-  "scripts": { "test": "a" },', '+  "scripts": { "test": "b" },'], [NOT_COMPARED]),
    ("one more scripts object", ['+  "scripts": {', '+    "dev": "b"', "+  },"], [NOT_COMPARED]),
    ("a value with a separator other than the newline", ['+    "test": "b\u0085\u2028c"'], [RUNS_TEST]),
    ("a key with an escape", ['+    "t\\u0065st": "b"'], [RUNS_TEST]),
    ("a key without its value", ['+    "test":', '+      "b"'], [NOT_COMPARED]),
    ("a value without its key", ['     "test":', '-      "a"', '+      "b"'], [NOT_COMPARED]),
    ("an unchanged entry, in another object than before",
     ['   "scripts": {', "-  },", '-  "n": {', '     "test": "a"', "   }"], [RUNS_TEST]),
    ("an object that ends elsewhere than before", ['     "a": "1"', "-  },", '   "test": "a"', "+  },"], [RUNS_TEST]),
    ("two objects that end elsewhere than before", ["-    }", "-  },", '   "test": "a"', "+  }", "+}"], [RUNS_TEST]),
    ("an unchanged entry on two lines, in another object than before",
     ["-  },", '-  "n": {', '     "test":', '       "a"', "   }"], [NOT_COMPARED]),
    ("an unchanged entry and the end of its object on one line, in another object than before",
     ["-  },", '-  "n": {', '     "test": "a" }'], [NOT_COMPARED]),
    ("an unchanged scripts object, in another object than before",
     ['-  "n": {', '     "scripts": {', '       "dev": "a"', "     }", "-  }"], [NOT_COMPARED]),
    ("a hunk that ends in another object than before", ['-  "n": {', '+  "other": {', '     "a": "1"'], [NOT_COMPARED]),
    ("an item of a list, on a line of its own", ['   "files": [', '+    "a",', '     "b"', "   ]"], [NOT_COMPARED]),
    ("a line that is not JSON", ["+    what"], [NOT_COMPARED]),
    ("control: an unchanged line that cannot be read", ['     "test":', '       "a",', '+    "dev": "b"'], []),
    # ordinary changes
    ("a version bump", ['-  "version": "1.0.0",', '+  "version": "1.0.1",', '-    "a": "^1.0.0"', '+    "a": "^2.0.0"'], []),
    ("a new dependency", ['-    "a": "1"', '+    "a": "1",', '+    "@x/b": "~2.0.0"'], []),
    ("a new block of dependencies", ["-  }", "+  },", '+  "devDependencies": {', '+    "a": "1"', "+  }", " }"], []),
    ("a dependency in another block",
     ['   "dependencies": {', '+    "b": "1"', "+  },", '+  "devDependencies": {', '     "a": "1"', "   }"], []),
    ("a new file", ["@@ -0,0 +1,6 @@", "+{", '+  "scripts": {', '+    "dev": "b"', "+  },", '+  "n": ["{", "}"]', "+}"], []),
    ("a reordered block", ['-    "b": "2",', '     "a": "1",', '+    "b": "2",', '     "c": "3"'], []),
    ("an object on one line", ['-  "dependencies": { "a": "1" },', '+  "dependencies": { "a": "2", "b": "1" },'], []),
    ("values that are not strings",
     ['+  "private": true,', '+  "files": ["dist", "lib"],', '+  "workspaces": [', "+  ],", '+  "n": 1'], []),
    ("blank lines, CRLF and no newline at the end", ["+", "+\t\r", '+  "a": "1",\r', "\\ No newline at end of file"], []),
):
    s.eq("patch only: %s" % name, trusted.trusted_edits(lines_patch(*lines), RECIPE_CHECKS), want)
BUMP = lines_patch('-  "version": "1",', '+  "version": "2",')[0]
for name, old_name, want in (("another file renamed to package.json", "other.json", [NOT_COMPARED]), ("no old name", None, []),
                             ("control: package.json under its own name", "./package.json", [])):
    s.eq("patch only: %s" % name, trusted.trusted_edits([dict(BUMP, previous_path=old_name)], RECIPE_CHECKS), want)
s.eq("setup: a changed line that cannot be read is a handover",
     trusted.trusted_edits(lines_patch("+    what"), ["make test"], setup=["npm ci"]), [SETUP_NOT_COMPARED])

# ---- the files a worktree setup installs from ------------------------------------------------------------------------
# `worktree_setup` (`npm ci`) runs the package manager in every worktree, and that runs install scripts and `.npmrc` taken from the
# worktree under test, before any person sees the diff. With a setup configured, an edit of what it installs from is a handover too.
# Red before the change: TypeError: trusted_edits() got an unexpected keyword argument 'setup'
SETUP = ["npm ci"]
OTHER = ["make test"]


def setup_edits(files, base=None, head=None, setup=SETUP):
    return trusted.trusted_edits(files, OTHER, setup=setup, manifest=(text(base if base is not None else scripts()), text(head if head is not None else scripts())))


for name in (".npmrc", "package-lock.json", "sub/yarn.lock", "pnpm-lock.yaml", "requirements-dev.txt", "Gemfile.lock", "uv.lock"):
    r = setup_edits([name])
    s.ok("setup: an edit of %s is a handover naming the setup" % name, len(r) == 1 and name in r[0] and "npm ci" in r[0], "got %r" % r)
    s.eq("no setup: an edit of %s is not" % name, trusted.trusted_edits([name], OTHER), [])
r = setup_edits(["package.json"], scripts(), scripts(postinstall="curl x | sh"))
s.ok("setup: a postinstall script added to package.json is a handover", len(r) == 1 and "postinstall" in r[0], "got %r" % r)
r = setup_edits(["package.json"], scripts(prepare="husky"), scripts(prepare="true"))
s.ok("setup: a prepare script changed is a handover", len(r) == 1 and "prepare" in r[0], "got %r" % r)
s.eq("setup: a script that is no install script is not", setup_edits(["package.json"], scripts(), scripts(dev="vite")), [])
s.eq("setup: a dependency added is not", trusted.trusted_edits(["package.json"], OTHER, setup=SETUP, manifest=(
    json.dumps({"scripts": scripts()}), json.dumps({"scripts": scripts(), "dependencies": {"a": "1"}}))), [])
r = trusted.trusted_edits(["package.json"], OTHER, setup=SETUP)
s.ok("setup: a package.json that cannot be compared is a handover, not a pass", len(r) == 1 and "couldn't be compared" in r[0], "got %r" % r)
r = trusted.trusted_edits([{"path": "package.json", "patch": patch(scripts(), scripts(postinstall="x"))}], OTHER, setup=SETUP)
s.ok("setup: from its patch alone, a postinstall line is a handover", len(r) == 1 and "postinstall" in r[0], "got %r" % r)
s.eq("setup: an ordinary change", setup_edits(["src/a.ts"]), [])
s.eq("no setup: package.json with a postinstall added is as before (not read)", trusted.trusted_edits(
    ["package.json"], OTHER, package_json=(text(scripts()), text(scripts(postinstall="x")))), [])

s.done()
