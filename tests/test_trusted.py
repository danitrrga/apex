#!/usr/bin/env python3
"""core.globs and core.trusted: which paths a glob names, and which edits of a PR hand the merge to a person.

Ports marshal's three glob cases (merge-decision-regressions.ts:83-85) and its trusted-edit cases
(evidence-regressions.ts:153-165, any package.json counting whole) with the recipe at `.claude/apex.json` in place of `.factory/setup.json`, plus what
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
"""
import os
import sys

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

# A pattern is built once however many paths it judges; 600 of them, more than `re` itself keeps.
# Red before (every call built its pattern): a second pass over the same globs builds none: got 1200, want 0
built, compile_ = [], globs.re.compile
many = ["dir%d/**" % i for i in range(600)]
globs.matches_any("a.ts", many, True), globs.matches_any("a.ts", many)
globs.re.compile = lambda *a: built.append(a) or compile_(*a)
try:
    globs.matches_any("b.ts", many, True), globs.matches_any("b.ts", many)
finally:
    globs.re.compile = compile_
s.eq("a second pass over the same globs builds none", len(built), 0)

# ---- marshal's cases, a package.json never read -----------------------------------------------------------------------

RECIPE = ".claude/apex.json"
PACKAGE = "The pull request edits %s, whose scripts a check or an install may run."


def edits(files, checks=("bun run test",)):
    return trusted.trusted_edits(files, checks)


s.eq("an ordinary change", edits(["src/a.ts"]), [])
r = edits([RECIPE])
s.ok("the recipe", len(r) == 1 and "edits the recipe its checks come from: " + RECIPE in r[0], "got %r" % r)
SHARED = ".claude/plasma-project.json"
for path in (SHARED, ".Claude/Plasma-Project.json"):
    s.eq("the project's shared settings, which hold checks too", edits([path]), ["The pull request edits the recipe its checks come from: %s." % path])
s.eq("control: a file named like them", edits(["plasma-project.json", SHARED + ".md"]), [])
r = edits([".github/workflows/ci.yml"])
s.ok("a workflow", len(r) == 1 and "edits CI workflows (.github/workflows/ci.yml)" in r[0], "got %r" % r)
# Red before (a package.json with no check that runs a package manager was an ordinary change): got [], want [...]
for path in ("package.json", "web/package.json", "Package.json"):
    for checks in (["npm test"], ["make test"], []):
        s.eq("%s, checks %r" % (path, checks), edits([path], checks), [PACKAGE % path])
s.eq("control: a file named like one", edits(["package.json.md", "xpackage.json"]), [])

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
s.eq("no checks: a file only a check would name is an ordinary change", trusted.trusted_edits(["Makefile", "bin/apex"], []), [])
r = trusted.trusted_edits(["Makefile", ".github/workflows/a.yml", "bin/apex"], ["make test", "python3 bin/apex test"])
s.ok("one reason per thing touched, checks given as plain commands", len(r) == 3, "got %r" % r)
r = trusted.trusted_edits(["./Makefile"], ["make test"])
s.ok("a leading ./ is not a different file", len(r) == 1, "got %r" % r)
for bad in (False, 0, "", 0.0, {}, 5, "make test", {"command": "make test"}):
    for read in (trusted.commands, lambda checks: trusted.trusted_edits(["Makefile"], checks)):
        try:
            got = read(bad)
        except (TypeError, ValueError) as e:
            got = str(e)
        s.eq("a non-list is refused: %r" % (bad,), got, "project.checks is %r, not a list of commands" % (bad,))
for none in (None, [], ()):  # control: these hold no checks
    s.eq("no checks: %r" % (none,), (trusted.commands(none), trusted.trusted_edits(["Makefile"], none)), ([], []))
s.eq("trusted reads the commands as written, minus the blank ones",
     trusted.raw_commands(["  a  ", "", {"command": " b"}, "  "]), ["  a  ", " b"])
s.eq("the gate's commands are the same ones, stripped", trusted.commands(["  a  ", "", {"command": " b"}, "  "]), ["a", "b"])
s.eq("a file named after a `&&`",
     len(trusted.trusted_edits(["scripts/b.sh"], ["echo hi && ./scripts/b.sh; true"])), 1)

# ---- what a package manager reads --------------------------------------------------------------------------------------
# It counts whatever the checks are, as a package.json does.
OTHER = ["make test"]
for name in (".npmrc", ".yarnrc", ".yarnrc.yml", "bunfig.toml", "pnpm-workspace.yaml", ".pnpmfile.cjs", ".pnpmfile.mjs", "package.yaml",
             "package.json5", ".pnp.cjs", ".yarn/releases/yarn-4.0.0.cjs", ".yarn/plugins/x.cjs", ".corepack.env", "binding.gyp", "Yarn.lock",
             "package-lock.json", "sub/yarn.lock", "pnpm-lock.yaml", "requirements-dev.txt", "Gemfile.lock", "uv.lock",
             "Cargo.lock", "go.sum", "deno.lock", "pdm.lock"):
    for checks in (["npm test"], ["node --test"], ["python3 -m pytest"], []):
        s.eq("%s, checks %r" % (name, checks), edits([name], checks), ["The pull request edits %s, which a package manager reads." % name])
s.eq("control: files named like them", edits(["uv.lock.md", "xpackage-lock.json", "npmrc"]), [])
s.eq("control: a package in yarn's cache", edits([".yarn/cache/x.zip"], ["yarn test"]), [])

# ---- a file that a check names ------------------------------------------------------------------------------------------
# Wherever the name stands, and from any folder, since a check may `cd` first: a file too many only hands over the merge.
# Red before the words of a command were normalised: FAIL: './scripts//b.sh' names scripts/b.sh: got [], want [...] (and the four other spellings)
for path, command in (("scripts/b.sh", "echo a\n./scripts/b.sh"), ("scripts/b.sh", "echo a # it's\n./scripts/b.sh"), ("scripts/b.sh", "python3 \\\n  scripts/b.sh"),
                      ("scripts/b.sh", "make && \\\n./scripts/b.sh"), ("scripts/b.sh", "echo a#b; ./scripts/b.sh"), ("scripts/b.sh", 'bash -c "./scripts/b.sh"'),
                      ("scripts/b.sh", "A=1 scripts/b.sh>log"), ("Scripts/B.sh", "./scripts/b.sh"), ("my scripts/b.sh", "'my scripts/b.sh'"), ("my b.sh", "./my\\ b.sh"),
                      ("web/x.sh", "cd web && ./x.sh"), ("web/x.py", "cd web && python3 x.py"), ("web/a/x.sh", "cd web && cd a && bash x.sh"), ("x.sh", "cd web && ../x.sh"),
                      ("scripts/b.sh", "./scripts//b.sh"), ("scripts/b.sh", "bash scripts/./b.sh"), ("scripts/b.sh", "web/../scripts/b.sh"), ("run", "web/../run"),
                      ("my scripts/b.sh", "'my scripts/a/..//b.sh'"),
                      ("web/run", "cd web && ./run"), ("api/x.sh", "(cd web && ./y.sh); (cd api && ./x.sh)")):
    s.eq("%r names %s" % (command, path), edits([path], [command]), ["The pull request edits %s, which the check `%s` runs." % (path, command)])
for path, command in (("bin/test", "python3 bin/apex test"), ("lib/index.js", "node src/index.js"), ("b.sh", "./scripts/b.sh"), ("scripts/b.sh", "./scripts/b.shx"),
                      ("scripts/b.sh", "./my-scripts/b.sh"), ("scripts/b.sh", "/opt/scripts/b.sh")):
    s.eq("%r does not name %s" % (command, path), edits([path], [command]), [])
s.eq("a Makefile, in any case of letters", len(edits(["MAKEFILE"], OTHER)), 1)
s.eq("the recipe and a workflow, in any case of letters", len(edits([".Claude/APEX.json", ".GitHub/Workflows/ci.yml"], [])), 2)

s.done()
