# copied-from: marshal-factory lib/trusted-checks.ts @999ad209598517a4c826073b5a0edc2a4097a4fa, ported to Python and
# generalised past Node: a table of the files each executor reads, and the script a check runs.
"""What a PR must not change if its own checks are to count as proof.

The checks are trusted (their commands come from the recipe, `project.checks` in `.claude/apex.json`), but a command is
only as honest as the files it runs. A PR that edits any of them hands the merge to a person, whatever its evidence says.
`trusted_edits` gives one reason per thing touched, and an empty list when the PR touches none:

- the recipe itself, `.claude/apex.json`, and the CI workflows, `.github/workflows/**`, always;
- the scripts of every `package.json` of the change, at any depth, that a check's command names after `npm`, `pnpm`, `yarn` or `bun`,
  with the `pre` and `post` scripts around them and the scripts they call; a file that cannot be compared (no patch, or one that
  `_patch_view` cannot read) counts whole;
- the package manager's own settings (SETTINGS, and `packageManager` of a package.json), at any depth, when a check or the worktree
  setup runs one, `npx`, `pnpx` and `bunx` included;
- the files of an executor named in a check (EXECUTORS: `make` and the Makefile, `pytest` or `tox` and their config and
  every `conftest.py`, `nox`, `ruff`, `mypy`, `eslint`, `tsc`, `vitest`, `jest`);
- the first argument of a check when it is a path of the repo (`bin/apex` of `python3 bin/apex test`, `./scripts/x.sh`), in the folder
  of a `cd` before it too.

Changed files are paths, or dicts `{"path", "previous_path", "patch"}`: a rename out of a trusted file counts through
`previous_path`, and a path in any case of letters, as some systems open it. Checks are commands, or dicts with a
`command` (`project.checks`); None means the repo has no recipe and its checks are the package.json scripts `test`, `lint`, `typecheck`
and `build`.

An install, by the worktree setup (`setup`, the commands of `project.worktree_setup`) or by a check (`npm ci`, `yarn`), runs what the
worktree holds before any person reads the diff: the lockfiles (INSTALL_INPUTS) and the install scripts (LIFECYCLE) count too.

Every word after the package manager's in its shell command may be the script's name: a word too many only hands over the merge.
After `exec`, `dlx` or `npx` the words are a program's.

Declared limits. What a script runs inside is not followed: a shell script, a Makefile target or a package.json script that calls
another file is trusted as far as the name goes. package.json is read from its patch alone, so a script is followed only through the
lines the patch shows. Not looked at: a name the shell builds (`npm run $X`), a script started by another runner (`node --run`, `run-s`,
`turbo`), other settings of `package.json` (`devEngines.packageManager`, `eslintConfig`, `jest`), what an install script of a dependency
runs, an install by a check with another tool (`pip`), and the manifests of other ecosystems than the lockfiles of INSTALL_INPUTS (the
build backend of a `pyproject.toml`). A version bump in a catalog of `pnpm-workspace.yaml` counts as an edit of the settings.

Imports only `apex.core.globs`.
"""
import json
import os
import posixpath
import re
import shlex

from apex.core import globs

RECIPE_PATH = ".claude/apex.json"
WORKFLOWS = [".github/workflows/**"]
PACKAGE_JSON = "package.json"
DEFAULT_CHECKS = ("test", "lint", "typecheck", "build")
# What an install reads, at any depth, and the package.json scripts it (or the packing of a package) runs by itself.
INSTALL_INPUTS = ["**/" + name for name in (
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "binding.gyp", "uv.lock",
    "poetry.lock", "Pipfile.lock", "Gemfile.lock", "composer.lock", "requirements*.txt")]
LIFECYCLE = ("preinstall", "install", "postinstall", "prepublish", "preprepare", "prepare", "postprepare", "prepublishOnly", "prepack",
             "postpack", "predependencies", "dependencies", "postdependencies", "pnpm:devPreinstall")
# What a package manager reads beside package.json that decides which program runs: its settings, its hooks, the copy of itself that a
# repository holds, what it loads before every script, and pnpm's other names of a package.json.
SETTINGS = ["**/" + name for name in (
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

# A package manager and the rest of its shell command, or one that runs a program (no rest). A quote opened after a space or a `=` holds
# what it holds, a `;` too.
_MANAGER = re.compile(r"""\b(?:(?:npx|pnpx|bunx)\b|(bun|npm|pnpm|yarn)\b((?:(?!\s(?:exec|dlx)\s)"""
                      r"""(?:(?<=[\s=])(["'])(?=\S)[^"'\n]*\3|>&|&>|[^;&|\n]))*(?:\s(?:exec|dlx)\s)?))""")
_WORD = re.compile(r"[\w:./@-]+")
_RUN = frozenset("run run-script rum urn".split())
_INSTALL = frozenset("add ci ic it cit sit i in ins inst insta instal install isnt isnta isntal isntall clean-install install-clean "
                     "isntall-clean install-test install-ci-test clean-install-test rebuild rb prune dedupe update up deploy".split())
# The scripts that npm's and pnpm's own words run; after `run` a word is a script's name and nothing else.
COMMANDS = dict(dict.fromkeys(_INSTALL | {"pack", "publish"}, LIFECYCLE), restart=("start", "stop"),
                **dict.fromkeys(("t", "tes", "tst"), ("test",)),
                **dict.fromkeys(("it", "cit", "sit", "install-test", "install-ci-test", "clean-install-test"), LIFECYCLE + ("test",)))
_PATTERN = re.compile(r"""(?<![^\s"'])/(?:\\.|[^\s"'/\\])+/(?![^\s"'])""")  # `pnpm run "/^test:/"` runs every script it matches
_YARN_VALUE = re.compile(r"\s--(?:cwd|network-timeout|network-concurrency|mutex|registry|cache-folder|modules-folder)\s+\S+")
_NO_WORD = re.compile(r"(?:\s+-\S*(?!\S))*\s*(?:\Z|[^\s\w@./-]|\d?>)")  # options alone: `yarn` installs
_SHELL = re.compile(r"""('[^']*'|"(?:\\.|[^"\\])*"|\\[^\n])|\\\n|(?<![^\s;&|()])#[^\n]*""", re.S)  # what is kept as it is, a continued line, a comment
_ENV = re.compile(r"[A-Za-z_]\w*=")
_INTERPRETER = re.compile(r"(?:python[\d.]*|py|bash|sh|zsh|dash|fish|node|bun|deno|ruby|perl|php|tsx|ts-node)\Z")
_SCRIPT_EXT = re.compile(r"\.(?:sh|bash|py|js|mjs|cjs|ts|rb|pl)\Z")
_PUNCTUATION = re.compile(r"[\s\[\]{},]*\Z")
_BRACKET = re.compile(r'("(?:[^"\\]|\\.)*(?:"|\\?\Z))(?:\s*:\s*([\[{]))?|([\[{])|([\]}])')  # a string (to the end when nothing
# closes it) and the bracket it names, or a bracket alone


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
    """The commands of a list of checks (strings, or dicts with a `command`) that are not blank, as written: a command is
    segmented as it was typed (a trailing backslash-space is an escaped space, and stripping it would leave a dangling backslash that
    shlex refuses). Anything but an iterable of checks raises, as it always has."""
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


def _touched(changed_files):
    """(the paths touched, in order, once each; {each package.json among them: its `_patch_view`}). The patch of another file renamed or
    copied to a package.json is against that file: it does not compare the package.json."""
    paths, patches = [], {}
    for entry in changed_files:
        entry = {"path": entry} if isinstance(entry, str) else entry
        names = [_norm(entry[key]) for key in ("path", "previous_path") if isinstance(entry.get(key), str) and entry[key]]
        paths += [name for name in dict.fromkeys(names) if name not in paths]
        if isinstance(entry.get("path"), str) and isinstance(entry.get("patch"), str):
            patches[names[0]] = entry["patch"] if len(set(names)) == 1 else None
    return paths, {path: _patch_view(patches.get(path)) for path in paths if posixpath.basename(path).lower() == PACKAGE_JSON}


def _line_entries(line):
    """The (key, value) entries of a line of package.json read alone, at any depth; None when the line is not whole entries, the last of
    which may open an object or a list."""
    if _PUNCTUATION.match(line):
        return []
    for tail in ("", "}", "]"):
        entries = []
        try:
            json.loads("{%s%s}" % (line.rstrip(", \t\r"), tail), object_pairs_hook=entries.extend)
        except ValueError:
            continue
        return entries
    return None


def _nest(place, line):
    """Move `place`, the brackets open since the start of a hunk (each by its key, a closing one when it was opened before), past `line`."""
    for key, named, opening, closing in _BRACKET.findall(line):
        if named or opening:
            place.append(key)
        elif closing and place and place[-1] not in ("]", "}"):
            place.pop()
        elif closing:
            place.append(closing)


def _patch_view(patch):
    """({key: values} of every `"key": "value"` the patch shows, the keys whose line it adds, removes or leaves in another object than
    before); None when there is no patch, such a line cannot be read or names `scripts` in a file that is not new, or a hunk ends in
    another object than before."""
    if patch is None:
        return None
    seen, changed, before, after = {}, set(), [], []
    for line in patch.split("\n") + ["@@"]:
        if line.startswith("@@"):
            if before != after:
                return None
            before, after = [], []
        if line[:1] not in (" ", "+", "-") or line.startswith(("+++", "---")):
            continue
        # The object a line starts in decides: an unchanged line moves both places alike, so it can end a difference, never begin one.
        moved = line[0] != " " or before != after
        entries = _line_entries(line[1:])
        if moved and (entries is None or "scripts" in dict(entries) and not patch.startswith("@@ -0,0 ")):
            return None
        for key, value in entries or ():
            if isinstance(value, str):
                seen.setdefault(key, []).append(value)
                if moved:
                    changed.add(key)
        if line[0] != "+":
            _nest(before, line[1:])
        if line[0] != "-":
            _nest(after, line[1:])
    return seen, changed


def _plain(command):
    """A shell line as the shell reads it: a continued line joined, a comment gone."""
    return _SHELL.sub(lambda m: (m.group(1) or "").replace("\\\n", ""), command)


def _segments(command):
    """The commands of a shell line split at `&&`, `||`, `;`, `|`, `&` and the end of a line, each as its words."""
    try:
        lexer = shlex.shlex(_plain(command), posix=True, punctuation_chars="();<>|&\n")
        lexer.whitespace, lexer.commenters, lexer.whitespace_split = " \t\r", "", True
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()
    segments, current = [], []
    for token in tokens:
        if token and all(c in "&|;()\n" for c in token):
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)
    return [seg for seg in segments if seg]


def _script_path(words):
    """The repo path a command starts with: its first word, or the first argument of an interpreter; else None."""
    i = 0
    while i < len(words) and _ENV.match(words[i]):
        i += 1
    if i >= len(words):
        return None
    first = words[i]
    if _INTERPRETER.match(os.path.basename(first)):
        j = i + 1
        while j < len(words) and words[j].startswith("-"):
            if words[j] in ("-m", "-c", "-e", "-p"):
                return None
            j += 1
        if j >= len(words):
            return None
        first = words[j]
    if first.startswith(("/", "~", "-")) or "://" in first:
        return None
    if "/" in first or _SCRIPT_EXT.search(first):
        return _norm(first)
    return None


def _runs(command, word):
    return re.search(r"(?<![\w.-])%s(?![\w-])" % re.escape(word), command) is not None


def _list(files):
    return "%s%s" % (", ".join(files[:3]), " and %d more" % (len(files) - 3) if len(files) > 3 else "")


def _managed(command):
    """What a shell line asks of its package managers, inside quotes too: (the words that may name a script, the text they stand in,
    whether it installs, whether a pattern names the scripts); None when it runs none. A comment is read too: it only adds words."""
    found, names, text, installs, pattern = False, set(), [], False, False
    for match in _MANAGER.finditer(command.replace("\\\n", "")):
        found, manager, rest = True, match.group(1), match.group(2) or ""
        words = _WORD.findall(rest)
        own = set(words[:next((i for i, word in enumerate(words) if word in _RUN), None)])  # the package manager's, not `run`'s
        if manager == "yarn" and _NO_WORD.match(_YARN_VALUE.sub("", rest)):
            own.add("install")
        names.update(words, *(COMMANDS[word] for word in own if word in COMMANDS))
        text.append(rest)
        installs = installs or not own.isdisjoint(_INSTALL)
        pattern = pattern or manager == "pnpm" and bool(_PATTERN.search(rest))
    return (names, "\n".join(text), installs, pattern) if found else None


def _script_reasons(views, commands, what, compared, always=()):
    """The handovers for the package.json scripts that `commands` run, by name, around one (`pre`, `post`) or called by one, or that
    `always` run."""
    bodies = {}
    for view in views.values():
        for name, values in view[0].items() if view else ():
            bodies.setdefault(name, []).extend(values)
    odd = {name: re.sub(r"\A(?:pre|post)(?=.)", "", name, flags=re.S) for name in bodies if name and not _WORD.fullmatch(name)}
    used, queue = set(), list(commands)
    while queue:
        names, text, _, pattern = _managed(queue.pop()) or ((), "", False, False)
        called = set(bodies) if pattern else {hook + name for name in names for hook in ("", "pre", "post")} & bodies.keys()
        called.update(name for name, around in odd.items() if around in text)
        for name in called - used:
            used.add(name)
            queue.extend(bodies[name])
    reasons = ["The pull request edits %s, and %s couldn't be compared with the base branch's." % (file, compared)
               for file, view in views.items() if view is None]
    hit = ["%s scripts.%s" % (file, name) for file, view in views.items() if view
           for name in sorted(view[1]) if name in used or name in always]
    return reasons + (["The pull request edits %s: %s." % (what, ", ".join(hit))] if hit else [])


def trusted_edits(changed_files, checks, setup=()):
    """Why this PR edits what its checks trust, one reason each; empty when it doesn't. `setup` is in the module's docstring."""
    touched, views = _touched(changed_files)
    recipe = _commands(checks)
    reasons = []

    def edited(patterns):
        return [f for f in touched if globs.matches_any(f, patterns, nocase=True)]

    if edited([RECIPE_PATH]):
        reasons.append("The pull request edits the recipe its checks come from: %s." % _list(edited([RECIPE_PATH])))
    if edited(WORKFLOWS):
        reasons.append("The pull request edits CI workflows (%s)." % _list(edited(WORKFLOWS)))

    asks = {c: _managed(c) for c in recipe}
    managed = next((c for c in recipe if asks[c]), None)
    if managed:
        reasons += _script_reasons(views, recipe, "the check scripts its checks run", "its scripts")
    settings = edited(SETTINGS)
    settings += ["%s packageManager" % f for f, view in views.items() if view and "packageManager" in view[1]]
    if settings and (managed or setup):
        reasons.append("The pull request edits %s, which the package manager of `%s` reads." % (_list(settings), managed or setup[0]))

    for name, words, files in EXECUTORS:
        command = next((c for c in recipe if any(_runs(c, w) for w in words)), None)
        if command is None:
            continue
        if edited(files):
            reasons.append("The pull request edits %s, which `%s` reads (%s)." % (_list(edited(files)), command, name))

    if setup:
        what = "the install scripts the worktree setup `%s` runs" % setup[0]
        reasons += _script_reasons(views, setup, what, what, LIFECYCLE)
    installer = "worktree setup `%s`" % setup[0] if setup else next(("check `%s`" % c for c in recipe if asks[c] and asks[c][2]), None)
    if installer and edited(INSTALL_INPUTS):
        reasons.append("The pull request edits %s, which the %s installs from and runs." % (_list(edited(INSTALL_INPUTS)), installer))

    paths, spelled = {}, {f.lower(): f for f in touched}
    for command in recipe:
        folder, folders = "", {""}
        for words in _segments(command):
            if words[0] == "cd":
                target = next((word for word in words[1:] if not word.startswith("-")), "")
                folder = posixpath.join(folder, target)
                folders |= {folder, target}
            path = _script_path(words)
            for name in sorted({_norm(posixpath.join(f, path)).lower() for f in folders} & spelled.keys()) if path else ():
                paths.setdefault(spelled[name], command)
    for path, command in paths.items():
        reasons.append("The pull request edits %s, which the check `%s` runs." % (path, command))
    return reasons
