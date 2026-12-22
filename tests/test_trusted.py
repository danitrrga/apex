#!/usr/bin/env python3
"""core.globs and core.trusted: which paths a glob names, and which edits of a PR hand the merge to a person.

Ports marshal's three glob cases (merge-decision-regressions.ts:83-85) and the eleven trusted-edit cases
(evidence-regressions.ts:153-165, package.json read from its patch) with the recipe at `.claude/apex.json` in place of `.factory/setup.json`, plus what
marshal has not: a case per executor in the data table (Makefile with `make test`, conftest.py with `pytest`, `bin/apex`
with `python3 bin/apex test`, and one row each for tox, nox, ruff, mypy, eslint, tsc, vitest, jest), renames, and a runner that is not in the check.

Seen red before the code existed (lib/apex/core/globs.py and trusted.py absent; the test stops at the import):
  FAIL: cannot import apex.core.globs / apex.core.trusted: cannot import name 'globs' from 'apex.core' (unknown location)

Controls, each seen red on a copy of the repo with one thing changed (first FAIL line shown):
  - `trusted_edits` that looks at package.json only (the plan's control), as three one-line changes:
      executors off:    FAIL: Makefile edited, check `make test`: one reason naming it: got []
      first-arg paths off: FAIL: bin/apex edited, check `python3 bin/apex test`: one reason naming it: got []
      recipe and CI off:   FAIL: the recipe: got []
  - `**` made `[^/]*` (stays in one dir):
      FAIL: ** inside a name spans dirs
  - a leading `**/` made `.*/` (misses the root):
      FAIL: ** spans zero or more dirs
  - a package.json with no patch passes:
      FAIL: a missing patch is a handover, not a pass: got []
  - `previous_path` ignored:
      FAIL: a rename out of a trusted file counts through previous_path: got []
  - a used script is not followed into the ones it calls:
      FAIL: a script the used script calls counts: got []
"""
import difflib
import json
import os
import subprocess
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
s = helpers.Suite()
try:
    from apex.core import globs, trusted  # noqa: E402
except ImportError as e:
    print("FAIL: cannot import apex.core.globs / apex.core.trusted: %s" % e)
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

RECIPE = ".claude/apex.json"


def scripts(**over):
    return dict({"test": "vitest", "lint": "eslint .", "dev": "next dev"}, **over)


def text(sc):
    return json.dumps({"name": "x", "scripts": sc}, indent=2) + "\n"


RECIPE_CHECKS = [{"name": "test", "command": "bun run test"}]


def patch(base, head):
    return "".join(difflib.unified_diff(base.splitlines(True), head.splitlines(True), "a/package.json", "b/package.json"))


def edits(files, base=None, head=None, checks=RECIPE_CHECKS, **setup):
    """marshal's `edits`: base and head are the package.json scripts, its entry carrying the patch between them."""
    change = patch(text(scripts() if base is None else base), text(scripts() if head is None else head))
    return trusted.trusted_edits([{"path": f, "patch": change} if f == "package.json" else f for f in files], checks, **setup)


ADDS_A_DEPENDENCY = [{"path": "package.json", "patch": patch(json.dumps({"scripts": scripts()}, indent=2),
                                                             json.dumps({"scripts": scripts(), "dependencies": {"a": "1"}}, indent=2))}]


s.eq("an ordinary change", edits(["src/a.ts"]), [])
r = edits([RECIPE])
s.ok("the recipe", len(r) == 1 and "edits the recipe its checks come from: " + RECIPE in r[0], "got %r" % r)
r = edits([".github/workflows/ci.yml"])
s.ok("a workflow", len(r) == 1 and "edits CI workflows (.github/workflows/ci.yml)" in r[0], "got %r" % r)
s.eq("the script a check runs", edits(["package.json"], scripts(), scripts(test="true")),
     ["The pull request edits the check scripts its checks run: package.json scripts.test."])
s.eq("a script no check uses", edits(["package.json"], scripts(), scripts(dev="vite")), [])
s.eq("a package.json change outside scripts, such as dependencies", trusted.trusted_edits(ADDS_A_DEPENDENCY, RECIPE_CHECKS), [])
chained = {"test": "bun run unit", "unit": "vitest"}
r = edits(["package.json"], scripts(**chained), scripts(**dict(chained, unit="true")))
s.ok("a script the used script calls counts", len(r) == 1 and "scripts.unit." in r[0], "got %r" % r)
r = edits(["package.json"], scripts(), scripts(lint="true"), checks=None)
s.ok("without a recipe the scripts named like the checks count", len(r) == 1 and "scripts.lint." in r[0], "got %r" % r)
r = trusted.trusted_edits(["package.json"], RECIPE_CHECKS)
s.ok("a missing patch is a handover, not a pass", len(r) == 1 and "couldn't be compared" in r[0], "got %r" % r)
r = edits(["package.json"], scripts(), {"dev": "next dev", "lint": "eslint ."})
s.ok("a removed used script counts", len(r) == 1 and "scripts.test" in r[0], "got %r" % r)
no_build = {"test": "vitest"}
r = edits(["package.json"], no_build, {"build": "true", **no_build}, checks=None)
s.ok("without a recipe, a check script the head adds counts", len(r) == 1 and "scripts.build." in r[0], "got %r" % r)
r = edits(["package.json"], scripts(**chained), {"extra": "true", **scripts(**dict(chained, test="bun run unit && bun run extra"))})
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
    (["bin/apex"], "python3 bin/apex test", "bin/apex"),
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
    (["Makefile"], "pytest"), (["conftest.py"], "make test"), (["bin/apex"], "python3 bin/other test"),
    (["tox.ini"], "ruff check ."), (["tsconfig.json"], "pytest"), (["scripts/x.sh"], "./scripts/y.sh"),
    (["Makefile"], "echo remake"), (["noxfile.py"], "pytest"),
):
    s.eq("%s edited, check `%s`: nothing" % (files[0], command), one(files, command), [])
s.eq("an absolute path is not the repo's", one(["x/y"], "/usr/bin/x/y test"), [])
s.eq("no checks: only the recipe and CI count", trusted.trusted_edits(["Makefile", "bin/apex"], []), [])
r = trusted.trusted_edits(["Makefile", ".github/workflows/a.yml", "bin/apex"], ["make test", "python3 bin/apex test"])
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

# ---- the lines of a package.json's patch ------------------------------------------------------------------------------
# A changed line is read alone, whatever entries it holds; one that cannot be read is not compared, and so is a handover.


def lines_patch(*lines, path="package.json"):
    return [{"path": path, "patch": "\n".join(lines if lines[0].startswith("@@") else ("@@ -1,9 +1,9 @@",) + lines)}]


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


def setup_edits(files, base=None, head=None):
    return edits(files, base, head, checks=OTHER, setup=SETUP)


for name in (".npmrc", "package-lock.json", "sub/yarn.lock", "pnpm-lock.yaml", "requirements-dev.txt", "Gemfile.lock", "uv.lock"):
    r = setup_edits([name])
    s.ok("setup: an edit of %s is a handover naming the setup" % name, len(r) == 1 and name in r[0] and "npm ci" in r[0], "got %r" % r)
    s.eq("no setup: an edit of %s is not" % name, trusted.trusted_edits([name], OTHER), [])
r = setup_edits(["package.json"], scripts(), scripts(postinstall="curl x | sh"))
s.ok("setup: a postinstall script added to package.json is a handover", len(r) == 1 and "postinstall" in r[0], "got %r" % r)
r = setup_edits(["package.json"], scripts(prepare="husky"), scripts(prepare="true"))
s.ok("setup: a prepare script changed is a handover", len(r) == 1 and "prepare" in r[0], "got %r" % r)
s.eq("setup: a script that is no install script is not", setup_edits(["package.json"], scripts(), scripts(dev="vite")), [])
s.eq("setup: a dependency added is not", trusted.trusted_edits(ADDS_A_DEPENDENCY, OTHER, setup=SETUP), [])
r = trusted.trusted_edits(["package.json"], OTHER, setup=SETUP)
s.ok("setup: a package.json that cannot be compared is a handover, not a pass", len(r) == 1 and "couldn't be compared" in r[0], "got %r" % r)
s.eq("setup: an ordinary change", setup_edits(["src/a.ts"]), [])
s.eq("no setup: package.json with a postinstall added is not read", edits(["package.json"], scripts(), scripts(postinstall="x"), checks=OTHER), [])

# ---- what a package manager runs and reads -----------------------------------------------------------------------------
# One row per decision: the files changed, the checks, the worktree setup and the reasons wanted. The forms of npm and pnpm were run (npm
# 11, pnpm 10); those of yarn and bun are their documentation's.


def bump(path="package.json"):
    return lines_patch('     "test": "a",', '-    "x": "^1.0.0"', '+    "x": "^2.0.0"', path=path)


def script(name, path="package.json"):
    return lines_patch('+    %s: "b",' % json.dumps(name), path=path)


def runs(*names, file="package.json"):
    return ["The pull request edits the check scripts its checks run: %s." % ", ".join("%s scripts.%s" % (file, n) for n in names)]


def reads(file, command):
    return ["The pull request edits %s, which the package manager of `%s` reads." % (file, command)]


def not_compared(path):
    return NOT_COMPARED.replace("package.json", path)


ROWS = {}
# the script a command names, wherever its options put the name
for command in ("npm run -s test", "npm run --silent test", "npm run-script test", "npm rum test", "npm --silent test", "npm --prefix web run test",
                "npm --prefix 'a;b' run test", "npm run 2>&1 test", "npm.cmd test", "npm t", "npm tst", "npm it --ignore-scripts",
                "npm install-ci-test", "pnpm -r test", "pnpm --filter web test", "pnpm --filter=web run test", "corepack pnpm@10 test",
                'pnpm run "/^(lint|te)/"', "pnpm exec npm test", "yarn workspace web test", "yarn run -T test", "bun run --filter '*' test",
                "npm run exec && npm test", "(npm test)", "x=$(npm test)", 'bash -c "npm test"', "bash -c 'cd web && npm run -s test'",
                "npx pnpm test", 'echo "$(echo "a # b")" && npm test',
                'bash -c "npm run lint" && npm test && echo "x"', "npm run lint\nnpm test", "npm run \\\n  test", "npm run lint # a\nnpm test"):
    ROWS["%r runs the script test" % command] = (script("test"), [command], [], runs("test"))
for command in ("npm run lint", "npm run test:unit", "npm run latest", "npm run lint --test", "npm run lint -- test/unit",
                "npm run lint && make test", "npm run lint; make test", "npm run lint\nmake test", "npm run lint | tee test",
                "pnpm exec vitest test", "npx test", "npm run t", "make test"):
    ROWS["%r does not run the script test" % command] = (script("test"), [command], [], [])
for name in ("@x/y", "a/b", "test:unit", "a b", "a+b"):
    ROWS["a script named %s" % name] = (script(name), ["npm run '%s'" % name], [], runs(name))
    ROWS["the script before one named %s" % name] = (script("pre" + name), ["npm run '%s'" % name], [], runs("pre" + name))
for name in ("start", "stop"):
    ROWS["`npm restart` runs the script %s" % name] = (script(name), ["npm restart"], [], runs(name))
ROWS.update({
    # the scripts around a script
    "pretest": (script("pretest"), ["npm test"], [], runs("pretest")),
    "posttest": (script("posttest"), ["pnpm -r test"], [], runs("posttest")),
    "pretest, the check says t": (script("pretest"), ["npm t"], [], runs("pretest")),
    "a script that pretest calls": (lines_patch('     "pretest": "npm run gen",', '+    "gen": "b",'), ["npm test"], [], runs("gen")),
    "the script before one that test calls": (lines_patch('     "test": "npm run unit",', '+    "preunit": "b",'), ["npm test"], [],
                                              runs("preunit")),
    "prelint, no check runs lint": (script("prelint"), ["npm test"], [], []),
    "a script named pre": (script("pre"), ["npm test"], [], []),
    # every package.json of the change, each against its own patch
    "a subfolder's script": (script("test", "web/package.json"), ["cd web && npm test"], [], runs("test", file="web/package.json")),
    "a subfolder's script, called by the root's": (
        lines_patch('     "test": "npm --prefix web run unit",') + script("unit", "web/package.json"), ["npm test"], [],
        runs("unit", file="web/package.json")),
    "a subfolder's package.json with no patch": (["web/package.json"], ["npm test"], [], [not_compared("web/package.json")]),
    "a subfolder's package.json, no check runs a package manager": (["web/package.json"], OTHER, [], []),
    "two files, the first edits the script": (script("test") + bump("web/package.json"), ["npm test"], [], runs("test")),
    "two files, the second edits the script": (bump() + script("test", "web/package.json"), ["npm test"], [], runs("test", file="web/package.json")),
    "two files, one with no patch": (bump() + ["web/package.json"], ["npm test"], [], [not_compared("web/package.json")]),
    "a package.json moved to another folder": ([dict(bump("b/package.json")[0], previous_path="a/package.json")], ["npm test"], [],
                                               [not_compared("b/package.json"), not_compared("a/package.json")]),
    "a subfolder's install script": (script("postinstall", "web/package.json"), OTHER, SETUP, [
        "The pull request edits the install scripts the worktree setup `npm ci` runs: web/package.json scripts.postinstall."]),
    "an install script, the worktree setup is another tool's": (script("postinstall"), OTHER, ["make deps"], [
        "The pull request edits the install scripts the worktree setup `make deps` runs: package.json scripts.postinstall."]),
    "a script the worktree setup runs": (script("deps"), OTHER, ["npm run deps"], [
        "The pull request edits the install scripts the worktree setup `npm run deps` runs: package.json scripts.deps."]),
    # ordinary changes
    "a dependency bump": (bump(), ["npm test"], [], []),
    "a dependency bump and its lockfiles": (bump() + bump("web/package.json") + ["package-lock.json", "pnpm-lock.yaml"],
                                            ["npm test", "npm run ci"], [], []),
    "a bump of the program a check runs": (lines_patch('-    "vitest": "^1.0.0"', '+    "vitest": "^2.0.0"'), ["pnpm exec vitest run"], [], []),
    "a script that no check runs": (script("dev") + script("dev", "web/package.json"), ["npm test"], [], []),
    "a bump of the program that npx runs": (lines_patch('-    "eslint": "^1.0.0"', '+    "eslint": "^2.0.0"'), ["npx eslint ."], [], []),
    "a package in yarn's cache": ([".yarn/cache/x.zip"], ["yarn test"], [], []),
})
# the package manager's own settings
for name in (".npmrc", ".yarnrc", ".yarnrc.yml", "bunfig.toml", "pnpm-workspace.yaml", ".pnpmfile.cjs", ".pnpmfile.mjs", "package.yaml",
             "package.json5", ".pnp.cjs", ".yarn/releases/yarn-4.0.0.cjs", ".yarn/plugins/x.cjs", ".corepack.env"):
    ROWS["%s, a check runs a package script" % name] = ([name], ["make lint", "npm test"], [], reads(name, "npm test"))
    ROWS["%s in a subfolder" % name] = (["web/" + name], ["npm test"], [], reads("web/" + name, "npm test"))
    ROWS["%s, a worktree setup" % name] = ([name], OTHER, SETUP, reads(name, "npm ci"))
    ROWS["%s, no package manager" % name] = ([name], OTHER, [], [])
for command in ("npm test -- --testPathPattern=/unit/", 'npm run lint -- "src/**/test/**"', "npm --prefix=/srv/app/ test", "pnpm -C /srv/app/ test",
                "npm --prefix /srv/ test"):
    ROWS["a dependency bump, the check is %r" % command] = (bump(), [command], [], [])
for command in ("npx eslint .", "pnpx vitest", "bunx vitest run"):
    ROWS["%r reads bunfig.toml" % command] = (["bunfig.toml"], [command], [], reads("bunfig.toml", command))
for name, checks, want in (("a check runs a package script", ["npm test"], reads("web/package.json packageManager", "npm test")),
                           ("a check runs npx", ["npx eslint ."], reads("web/package.json packageManager", "npx eslint .")),
                           ("no package manager", OTHER, [])):
    ROWS["packageManager, %s" % name] = (script("packageManager", "web/package.json"), checks, [], want)
# a check that installs reads what a worktree setup installs from
for command in ("npm ci", "npm install", "npm i", "npm it", "npm cit", "npm add", "npm clean-install", "npm --silent ci && make test",
                "npm run build; npm ci", 'bash -c "npm run build" && npm ci && echo "x"', "pnpm install --frozen-lockfile", "yarn",
                'npm run lint # a "b\nnpm ci && echo "c"', "yarn --immutable && make test", "yarn --cwd web", "yarn --cwd web --frozen-lockfile", "yarn --network-timeout 100000", 'bash -c "yarn --mutex network"',
                "pnpm rebuild", "npm rb", "pnpm prune", "pnpm dedupe", "pnpm update", "pnpm up", "pnpm --filter web deploy out",
                "yarn # packages", 'bash -c "yarn"', "yarn >log", "yarn install", "bun install"):
    ROWS["%r installs from the lockfile" % command] = (["web/package-lock.json"], [command], [], [
        "The pull request edits web/package-lock.json, which the check `%s` installs from and runs." % command])
    ROWS["%r runs the script prepare" % command] = (script("prepare"), [command], [], runs("prepare"))
for command in ("npm test", "npm run ci", "npm run install", "pnpm run -r ci", "yarn test", "yarn --cwd web test", "yarn run build", "npm pack --dry-run", "test -f yarn.lock", "make ci",
                "npm run lint -- --install"):
    ROWS["%r installs nothing" % command] = (["package-lock.json"], [command], [], [])
for command in ("npm pack --dry-run", "pnpm pack", "npm publish --dry-run"):
    for name in ("prepare", "prepack", "postpack", "prepublishOnly"):
        ROWS["%r runs the script %s" % (command, name)] = (script(name), [command], [], runs(name))
ROWS["`npm run pack` does not run the script prepare"] = (script("prepare"), ["npm run pack"], [], [])
for checks, setup, reader in ((["npm ci"], [], "check"), (OTHER, SETUP, "worktree setup")):
    ROWS["binding.gyp, a %s installs" % reader] = (["binding.gyp"], checks, setup, [
        "The pull request edits binding.gyp, which the %s `npm ci` installs from and runs." % reader])
for name in ("preinstall", "install", "postinstall", "prepublish", "dependencies", "pnpm:devPreinstall"):
    ROWS["an install runs the script %s" % name] = (script(name), ["npm ci"], [], runs(name))
# a check of more than one line
for command in ("echo a\n./scripts/b.sh", "echo a # it's\n./scripts/b.sh", "# a \\\n./scripts/b.sh", "python3 \\\n  scripts/b.sh", "make && \\\n./scripts/b.sh",
                "echo a#b; ./scripts/b.sh"):
    ROWS["%r starts scripts/b.sh" % command] = (["scripts/b.sh"], [command], [], [
        "The pull request edits scripts/b.sh, which the check `%s` runs." % command])
for command in ("echo a # ./scripts/b.sh", "# a; ./scripts/b.sh", "echo \\\n./scripts/b.sh", "echo 'a\n./scripts/b.sh'"):
    ROWS["%r does not start scripts/b.sh" % command] = (["scripts/b.sh"], [command], [], [])
# a `cd` before it names the folder of a file that a check starts, whatever a subshell does with it
for path, command in (("web/x.sh", "cd web && ./x.sh"), ("web/a/x.sh", "cd web && cd a && bash x.sh"), ("web/x.sh", "cd -P web >/dev/null && ./x.sh"), ("x.sh", "cd web && ../x.sh"),
                      ("x.sh", "(cd web && make); ./x.sh"), ("api/x.sh", "(cd web && ./y.sh); (cd api && ./x.sh)")):
    ROWS["%r starts %s" % (command, path)] = ([path], [command], [], [
        "The pull request edits %s, which the check `%s` runs." % (path, command)])
ROWS["`cd web && ./x.sh` does not start api/x.sh"] = (["api/x.sh"], ["cd web && ./x.sh"], [], [])
# a path in another case of letters is the same file on some systems
ROWS.update({
    "the recipe, in any case of letters": ([".Claude/APEX.json"], [], [], ["The pull request edits the recipe its checks come from: .Claude/APEX.json."]),
    "a workflow, in any case of letters": ([".GitHub/Workflows/ci.yml"], [], [], ["The pull request edits CI workflows (.GitHub/Workflows/ci.yml)."]),
    "a Makefile, in any case of letters": (["MAKEFILE"], OTHER, [], ["The pull request edits MAKEFILE, which `make test` reads (make)."]),
    "a check's file, in any case of letters": (["Scripts/B.sh"], ["./scripts/b.sh"], [], [
        "The pull request edits Scripts/B.sh, which the check `./scripts/b.sh` runs."]),
    "a package.json, in any case of letters": (script("test", "Package.json"), ["npm test"], [], runs("test", file="Package.json")),
    "settings, in any case of letters": (["PNPM-Workspace.yaml"], ["pnpm test"], [], reads("PNPM-Workspace.yaml", "pnpm test")),
    "a lockfile, in any case of letters": (["Yarn.lock"], OTHER, ["yarn"], [
        "The pull request edits Yarn.lock, which the worktree setup `yarn` installs from and runs."]),
})


def row(name, module=trusted):
    files, checks, setup, _ = ROWS[name]
    return module.trusted_edits(files, checks, setup=setup)


for name, (_, _, _, want) in ROWS.items():
    s.eq(name, row(name), want)

# The largest patches: each is read in a process of its own that is stopped at the limit, so code that is too slow fails and never hangs.
LIMIT_S = 5 * helpers.time_scale()
CHAIN = ['     "s%d": "npm run s%d",' % (n, n + 1) for n in range(3000)]
DEPENDENCIES = ['+    "d%d": "^1.0.%d",' % (n, n) for n in range(3000)]
READ = "import json, sys; sys.path.insert(0, sys.argv[1]); from apex.core import trusted; print(json.dumps(trusted.trusted_edits(*json.load(sys.stdin))))"
for name, lines, want in (
    ("a chain of 3000 scripts", CHAIN + ['+    "s3000": "b"'], runs("s3000")),
    ("a chain of 3000 scripts with a space in the name", [x.replace('"s', '"s ').replace("run s", "run 's ").replace('",', "'\",") for x in CHAIN]
     + ['+    "s 3000": "b"'], runs("s 3000")),
    ("a script of 200 KB beside 3000 dependencies", ['     "test": "npm run %s",' % ("a b " * 50000)] + DEPENDENCIES + ['+    "b": "c"'], runs("b")),
    ("a line of 200 KB with a quote that nothing closes", ['     "test": "%s' % ('\\"' * 100000), '+    "test": "b"'], runs("test")),
):
    began = time.monotonic()
    try:
        r = subprocess.run([sys.executable, "-c", READ, os.path.join(ROOT, "lib")], input=json.dumps([lines_patch(*lines), ["npm test", "npm run s0", "npm run 's 0'"]]),
                           capture_output=True, text=True, timeout=LIMIT_S)
        got = json.loads(r.stdout) if r.returncode == 0 else r.stderr[-300:]
    except subprocess.TimeoutExpired:
        got = "stopped after %d s" % LIMIT_S
    if "--times" in sys.argv:
        print("%s: %.2f s" % (name, time.monotonic() - began))
    s.eq("%s, within the limit" % name, got, want)

# One planted break per protection: (the text of trusted.py, what replaces it, the row that must then fail).
BREAKS = [
    ('for hook in ("", "pre", "post")', 'for hook in ("",)', "pretest"),
    ('r"\\A(?:pre|post)(?=.)"', 'r"(?!)"', "the script before one named a b"),
    ("queue.extend(bodies[name])", "pass", "a script that pretest calls"),
    ('**dict.fromkeys(("t", "tes", "tst"), ("test",)),', "", "'npm t' runs the script test"),
    ('LIFECYCLE + ("test",)', "LIFECYCLE", "'npm it --ignore-scripts' runs the script test"),
    ("if word in _RUN)", "if False)", "'npm run t' does not run the script test"),
    ("called.update(name for name, around in odd.items() if around in text)", "pass", "a script named a b"),
    ("set(bodies) if pattern else", "set() if pattern else", "'pnpm run \"/^(lint|te)/\"' runs the script test"),
    ("""[^\\s"'/\\\\])+/""", """[^\\s"'\\\\])+/""", "a dependency bump, the check is 'pnpm -C /srv/app/ test'"),
    ('manager == "pnpm" and bool(', "bool(", "a dependency bump, the check is 'npm --prefix /srv/ test'"),
    ("(?:npx|pnpx|bunx)\\b|", "", "'npx eslint .' reads bunfig.toml"),
    ("(?:npx|pnpx|bunx)\\b|(bun|", "(npx|bun|", "'npx test' does not run the script test"),
    ("""(?:(?<=[\\s=])(["'])(?=\\S)[^"'\\n]*\\3|""", "(?:()(?!)|", "\"npm --prefix 'a;b' run test\" runs the script test"),
    (">&|&>|", "", "'npm run 2>&1 test' runs the script test"),
    ("(?!\\s(?:exec|dlx)\\s)", "", "a bump of the program a check runs"),
    ("[^;&|\\n]", "[^;&|]", "'npm run lint\\nmake test' does not run the script test"),
    ('command.replace("\\\\\\n", "")', "_plain(command)", """'echo "$(echo "a # b")" && npm test' runs the script test"""),
    ('command.replace("\\\\\\n", "")', "command", "'npm run \\\\\\n  test' runs the script test"),
    ("posixpath.basename(path).lower() == PACKAGE_JSON", "path == PACKAGE_JSON", "a subfolder's script"),
    ("posixpath.basename(path).lower() == PACKAGE_JSON", "posixpath.basename(path) == PACKAGE_JSON", "a package.json, in any case of letters"),
    ("_patch_view(patches.get(path))", "_patch_view(next(iter(patches.values()), None))", "two files, the second edits the script"),
    ("if len(set(names)) == 1 else None", "", "a package.json moved to another folder"),
    ("if settings and (managed or setup):", "if settings and setup:", ".yarnrc.yml, a check runs a package script"),
    ("if settings and (managed or setup):", "if settings and managed:", ".yarnrc.yml, a worktree setup"),
    ('if view and "packageManager" in view[1]', "if False", "packageManager, a check runs a package script"),
    ("if asks[c] and asks[c][2]", "if False", "'npm ci' installs from the lockfile"),
    ('dict.fromkeys(_INSTALL | {"pack", "publish"}, LIFECYCLE)', "{}", "'npm ci' runs the script prepare"),
    ('_INSTALL | {"pack", "publish"}', "_INSTALL", "'npm pack --dry-run' runs the script prepare"),
    ('own.add("install")', "pass", "'yarn' installs from the lockfile"),
    ('_YARN_VALUE.sub("", rest)', "rest", "'yarn --cwd web' installs from the lockfile"),
    ('"bun.lockb", "binding.gyp",', '"bun.lockb",', "binding.gyp, a check installs"),
    ("_script_reasons(views, setup, what, what, LIFECYCLE)", "_script_reasons(views, (), what, what, LIFECYCLE)", "a script the worktree setup runs"),
    ("_script_reasons(views, setup, what, what, LIFECYCLE)", "_script_reasons(views, setup, what, what)",
     "an install script, the worktree setup is another tool's"),
    ("patterns, nocase=True)", "patterns)", "settings, in any case of letters"),
    ("spelled = {}, {f.lower(): f for f in touched}", "spelled = {}, {f: f for f in touched}", "a check's file, in any case of letters"),
    ("folders |= {folder, target}", "pass", "'cd web && ./x.sh' starts web/x.sh"),
    ('punctuation_chars="();<>|&\\n"', 'punctuation_chars="();<>|&"', "'echo a\\n./scripts/b.sh' starts scripts/b.sh"),
    ("|\\\\\\n|(?<", "|(?!)|(?<", "'make && \\\\\\n./scripts/b.sh' starts scripts/b.sh"),
    ("(?<![^\\s;&|()])#[^\\n]*", "(?!)", "\"echo a # it's\\n./scripts/b.sh\" starts scripts/b.sh"),
]
with open(trusted.__file__, encoding="utf-8") as f:
    SOURCE = f.read()
for old, new, name in BREAKS:
    s.eq("trusted.py holds the text to break, once: %s" % old, SOURCE.count(old), 1)
    broken = types.ModuleType("broken")
    exec(compile(SOURCE.replace(old, new), "broken", "exec"), broken.__dict__)
    s.ok("control: %r in place of %r fails the row `%s`" % (new, old, name), row(name, broken) != ROWS[name][3], repr(row(name, broken)))

s.done()
