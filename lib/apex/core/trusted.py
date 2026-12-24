# copied-from: marshal-factory lib/trusted-checks.ts @999ad209598517a4c826073b5a0edc2a4097a4fa, ported to Python and
# generalised past Node: a table of the files each executor reads, and the script a check runs.
"""What a PR must not change if its own checks are to count as proof.

The checks are trusted (their commands come from the recipe, `project.checks` in `.claude/apex.json`), but a command is
only as honest as the files it runs. A PR that edits any of them hands the merge to a person, whatever its evidence says.
`trusted_edits` gives one reason per thing touched, and an empty list when the PR touches none:

- the recipe itself, `.claude/apex.json` or the project's shared settings `.claude/plasma-project.json`, the CI workflows,
  `.github/workflows/**`, and every `package.json`, always: what it holds is not read, so a dependency bump counts too;
- the package manager's settings and the lockfiles (PACKAGE_FILES), at any depth, when a check names a package manager or a
  worktree setup (`setup`, the commands of `project.worktree_setup`) is configured: an install runs what the worktree holds before
  any person reads the diff;
- the files of an executor named in a check (EXECUTORS: `make` and the Makefile, `pytest` or `tox` and their config and
  every `conftest.py`, `nox`, `ruff`, `mypy`, `eslint`, `tsc`, `vitest`, `jest`);
- a file whose path a check names (`bin/apex` of `python3 bin/apex test`, `./scripts/x.sh`), from the root or from any folder above the
  file, since a check may `cd` first.

Changed files are paths, both names of a rename (the callers give both), in any case of letters, as some systems open them. Checks are
commands, or dicts with a `command` (`project.checks`); None means the repo has no recipe and its checks are the package.json scripts
`test`, `lint`, `typecheck` and `build`.

Declared limits. What a script runs inside is not followed: a shell script or a Makefile target that calls another file is trusted as
far as the name goes. Not looked at: a name the shell builds (`./$X`), what an install script of a dependency runs, and the manifests of
other ecosystems than the lockfiles of PACKAGE_FILES (the build backend of a `pyproject.toml`).

Imports only `apex.core.globs`.
"""
import json
import posixpath
import re

from apex.core import globs

RECIPE_PATHS = [".claude/apex.json", ".claude/plasma-project.json"]
WORKFLOWS = [".github/workflows/**"]
PACKAGE_JSON = "package.json"
DEFAULT_CHECKS = ("test", "lint", "typecheck", "build")
# What a package manager reads or installs from beside package.json: the lockfiles, its settings, its hooks, the copy of itself that a
# repository holds, what it loads before every script, and pnpm's other names of a package.json.
PACKAGE_FILES = ["**/" + name for name in (
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "binding.gyp", "uv.lock",
    "poetry.lock", "Pipfile.lock", "Gemfile.lock", "composer.lock", "requirements*.txt",
    ".npmrc", ".yarnrc", ".yarnrc.yml", "bunfig.toml", "pnpm-workspace.yaml", ".corepack.env", ".pnpmfile.*", ".yarn/releases/**",
    ".yarn/plugins/**", ".pnp.*", "package.yaml", "package.json5")]

# One row per executor: (name, the words of a command that run it, the files it reads). A glob with a leading `**/`
# also names the root. A new executor is a new row.
EXECUTORS = [
    ("make", ("make", "gmake"), ["**/Makefile", "**/GNUmakefile"]),
    ("pytest", ("pytest", "py.test", "tox"), ["pyproject.toml", "setup.cfg", "pytest.ini", "tox.ini", "**/conftest.py"]),
    ("nox", ("nox",), ["noxfile.py"]),
    ("ruff", ("ruff",), ["ruff.toml", ".ruff.toml", "pyproject.toml"]),
    ("mypy", ("mypy",), ["mypy.ini", ".mypy.ini", "setup.cfg", "pyproject.toml"]),
    ("eslint", ("eslint",), ["eslint.config.*", ".eslintrc", ".eslintrc.*", ".eslintignore"]),
    ("tsc", ("tsc",), ["**/tsconfig.json", "**/tsconfig.*.json"]),
    ("vitest", ("vitest",), ["vitest.config.*", "vitest.workspace.*", "vite.config.*"]),
    ("jest", ("jest",), ["jest.config.*", "jest.setup.*"]),
]

_MANAGER = re.compile(r"\b(?:npm|npx|pnpm|pnpx|yarn|bun|bunx)\b")
_SCRIPT_EXT = re.compile(r"\.(?:sh|bash|py|js|mjs|cjs|ts|rb|pl)\Z", re.I)


def scripts_of(package_json):
    """The string-valued `scripts` of a package.json text; None when it is missing or not JSON."""
    if package_json is None:
        return None
    try:
        data = json.loads(package_json)
    except ValueError:
        return None
    scripts = data.get("scripts") if isinstance(data, dict) else None
    if not isinstance(scripts, dict):
        return {}
    return {k: v for k, v in scripts.items() if isinstance(v, str)}


def _norm(path):
    path = posixpath.normpath(path)
    return path[2:] if path.startswith("./") else path


def raw_commands(checks):
    """The commands of a list of checks (strings, or dicts with a `command`) that are not blank, as written. Anything but an iterable of checks raises, as it always has."""
    out = []
    for check in checks:
        command = check.get("command") if isinstance(check, dict) else check
        if not isinstance(command, str):
            raise ValueError("a check is a command or a dict with a command, got %r" % (check,))
        if command.strip():
            out.append(command)
    return out


def commands(checks):
    """The commands the gate runs: the non-blank commands of the checks, stripped (`evidence.plan_checks` reads its recipe through
    this). `trusted_edits` reads the same commands through `raw_commands`, so what is watched is what is run."""
    return [c.strip() for c in raw_commands(checks or [])]


def _commands(checks):
    if checks is None:
        return ["npm run %s" % name for name in DEFAULT_CHECKS]
    return raw_commands(checks)


def _plain(word):
    """A path of a command without its `//`, `/./` and `a/..`; one left with no folder keeps a `./`, which says it is a path."""
    path = posixpath.normpath(word.group())
    return path if "/" in path else "./" + path


def _names(command, path):
    """Whether a command names the changed file `path`, whole or from a folder above it, as an argument or a comment too: a file too many
    only hands over the merge. A bare word counts when it has a script's extension (`cd web && python3 x.py`): `test` is no file."""
    command = re.sub(r"[^\s;&|()<>=`]*/[^\s;&|()<>=`]*", _plain, re.sub(r"[\\'\"]", "", command))
    parts = path.split("/")
    for i in range(len(parts)):
        tail = "/".join(parts[i:])
        dots = "*" if "/" in tail or _SCRIPT_EXT.search(tail) else "+"
        if re.search(r"(?<![\w./-])(?:\.{1,2}/+)%s%s(?![\w/-])" % (dots, re.escape(tail)), command, re.I):
            return True
    return False


def _runs(command, word):
    return re.search(r"(?<![\w.-])%s(?![\w-])" % re.escape(word), command) is not None


def _list(files):
    return "%s%s" % (", ".join(files[:3]), " and %d more" % (len(files) - 3) if len(files) > 3 else "")


def trusted_edits(changed_files, checks, setup=()):
    """Why this PR edits what its checks trust, one reason each; empty when it doesn't. `setup` is in the module's docstring."""
    touched = list(dict.fromkeys(_norm(path) for path in changed_files))
    recipe = _commands(checks)
    reasons = []

    def edited(patterns):
        return [f for f in touched if globs.matches_any(f, patterns, nocase=True)]

    if edited(RECIPE_PATHS):
        reasons.append("The pull request edits the recipe its checks come from: %s." % _list(edited(RECIPE_PATHS)))
    if edited(WORKFLOWS):
        reasons.append("The pull request edits CI workflows (%s)." % _list(edited(WORKFLOWS)))
    if edited(["**/" + PACKAGE_JSON]):
        reasons.append("The pull request edits %s, whose scripts a check or an install may run." % _list(edited(["**/" + PACKAGE_JSON])))
    manager = "worktree setup `%s`" % setup[0] if setup else next(("check `%s`" % c for c in recipe if _MANAGER.search(c)), None)
    if manager and edited(PACKAGE_FILES):
        reasons.append("The pull request edits %s, which the package manager of the %s reads." % (_list(edited(PACKAGE_FILES)), manager))

    for name, words, files in EXECUTORS:
        command = next((c for c in recipe if any(_runs(c, w) for w in words)), None)
        if command is None:
            continue
        if edited(files):
            reasons.append("The pull request edits %s, which `%s` reads (%s)." % (_list(edited(files)), command, name))

    for path in touched:
        command = next((c for c in recipe if _names(c, path)), None)
        if command:
            reasons.append("The pull request edits %s, which the check `%s` runs." % (path, command))
    return reasons
