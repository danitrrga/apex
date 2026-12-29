"""The state of `.apex/`: where it is, its subproject, milestone, phase and subphase folders, the session file, the
TSV writers, and the making, cancelling and checking of those folders. The single writer of audit.tsv is
`append_audit`; nothing else in the framework writes that file.

referent: pstack plugins/pstack/skills/show-me-your-work/scripts/log.sh @36885ea, rules reimplemented in Python (tab,
newline and CR become a space; one write per row), not copied.

Every path resolves against the main checkout (config.main_checkout), never against the folder the caller stands in:
a linked worktree has none of the ignored files. The one exception is `plan_root` in a repository whose default
branch is protected and whose `.apex/` is tracked there: the session's own worktree holds the live copy and reaches
the default branch through the phase's pull request. The signal is `project.default_branch_protected: true` in
`.claude/apex.json`; without it, or with `project.docs_branch` (the documents are on `apex-docs`, checked out in the main
checkout's `.apex/`), `plan_root` never leaves the main checkout.

Reading creates nothing. Rejections raise StateError before anything is written. A path outside a git repository is
config.ConfigError, whose message names the fix.

Imports only the standard library, config and sysutil.
"""
import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from apex import config, sysutil

PLAN_DIR = ".apex"
OLD_PLAN_DIR = ".fwx"  # its former name
AUDIT_COLUMNS = ("date", "kind", "sha", "detail", "rc")
AUDIT_KINDS = ("evidence", "stage", "round", "author")
CLOSED_STAGES = ("closed", "cancelled")

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_MILESTONE = re.compile(r"v\d+(\.\d+)?\Z")  # v1, or a version with a dot: v1.102
_PHASE = re.compile(r"\d+(\.\d+)*-.+\Z", re.S)  # NN-slug, NN.M-slug, NN.M.K-slug
_SUBPHASE = re.compile(r"\d+\.\d+-.+\Z", re.S)  # NN.M-slug inside a phase
_CONTROL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f-\x9f]")  # the control characters but the tab, which parts the cells
_STAGE_WORD = re.compile(r"[a-z][a-z-]*(\s|\Z)")
_ISSUE = re.compile(r"(?:#|[A-Z][A-Z0-9]*-)?([1-9][0-9]*)\Z")  # group 1 is the folder number
ISSUE_FORMS = "42, '#42' in quotes, or VIT-42"  # 42 first: bash and PowerShell read an unquoted #42 as a comment
_SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")
# `.apex/[subprojects/<name>/]milestones/vN/phases/NN-slug`: the only folders `phase remove` and `subphase new` act on
_PHASE_PATH = re.compile(r"(^|/)" + re.escape(PLAN_DIR) + r"/(subprojects/[^/]+/)?milestones/v\d+(\.\d+)?/phases/\d+(\.\d+)*-[^/]+\Z")
_TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
_CLOSED_HEAL = re.compile(r"(?:\s|<!--(?:(?!-->)[\s\S])*-->)*# .*\n\s*Closed: \d{4}-\d\d-\d\d\b")  # `Closed: <date>` directly under the title of a heal's status.md, a note above it or not
_TEMPLATE_NOTE = re.compile(r"<!-- (referent|copied-from)\b.*-->\s*\Z")


class StateError(Exception):
    """A write or a lookup the state layer refuses; the message says why and nothing was written."""


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _git(cwd, *args):
    try:
        return subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        raise StateError("cannot run git (%s)" % e)


def _num_key(name):
    """Sort key of a folder name `NN[.M[.K]]-slug`: the numbers as a tuple, then the name (12.2 < 12.2.1 < 12.3 < 12.10)."""
    return (tuple(int(n) for n in re.match(r"\d+(\.\d+)*", name).group(0).split(".")), name)


def _plain(name, parent):
    """StateError, one line, when the folder `name` of `parent` is not a `_NAME`."""
    if not _NAME.match(name):
        raise StateError("the folder %r in %r has a name apex does not take: a name starts with a letter or a digit and holds only A-Z a-z 0-9 . _ - (rename the folder)" % (name, Path(parent).as_posix()))


def check_names(path):
    """`_plain` of every folder of `path` below its last `.apex`: a path somebody gives is judged as `_dirs` judges what it lists."""
    parts = os.path.abspath(str(path)).split(os.sep)
    for i in range(len(parts) - parts[::-1].index(PLAN_DIR), len(parts)) if PLAN_DIR in parts else ():
        _plain(parts[i], os.sep.join(parts[:i]))


def _dirs(parent, pattern):
    """The folders of `parent` whose name `pattern` takes; one whose name is not a `_NAME` is refused, not left out."""
    try:
        names = os.listdir(parent)
    except (FileNotFoundError, NotADirectoryError):
        return []
    found = [n for n in names if pattern.match(n) and os.path.isdir(os.path.join(parent, n))]
    for n in found:
        _plain(n, parent)
    return found


# ---- where things are ---------------------------------------------------------------------------------------------

def plan_path(path):
    """A part's path from its last `.apex` folder on, `/` separated, so the phase's runs are found from the main checkout once their worktree is gone;
    a path with no `.apex` is its own normalized self."""
    parts = os.path.normcase(os.path.normpath(path or "")).replace("\\", "/").split("/")
    return "/".join(parts[len(parts) - parts[::-1].index(PLAN_DIR):]) if PLAN_DIR in parts else "/".join(parts)


def part_in(part, folder):
    """Whether the part folder `part` is `folder` or inside it, whichever checkout each path names (`plan_path`)."""
    p, f = plan_path(part), plan_path(folder)
    return p == f or p.startswith(f + "/")


def run_states(runs_dir, part_dir=None):
    """[(run, state)] of each run of `runs_dir` that has a state.json, oldest first by its start (run ids sort wrong as text: `-10` before `-2`); the
    state is None when the file is there and holds no readable object. With `part_dir`, only the runs whose part is that folder or inside it."""
    found = []
    for name in os.listdir(runs_dir) if os.path.isdir(runs_dir) else []:
        try:
            st = sysutil.read_json(os.path.join(runs_dir, name, "state.json"))
        except (FileNotFoundError, NotADirectoryError):  # a lock file, or the folder of a run that never started
            continue
        except (OSError, ValueError):
            st = None
        st = st if isinstance(st, dict) else None
        if part_dir is None or (st and isinstance(st.get("part_dir"), str) and part_in(st["part_dir"], part_dir)):
            found.append((name, st))
    def start(x):
        at = (x[1] or {}).get("started")
        return (at if isinstance(at, (int, float)) and not isinstance(at, bool) else 0, x[0])

    found.sort(key=start)
    return found


def _protected_worktree(main, cwd):
    """The worktree holding the live `.apex/` when the default branch is protected and `.apex/` is tracked there, else
    None: with the documents on `apex-docs`, a branch older than their move still tracks a stale copy. The cheap tests come first:
    the common case (no worktree, or nothing tracked) reads no configuration."""
    r = _git(os.getcwd() if cwd is None else cwd, "rev-parse", "--show-toplevel")
    top = os.path.normpath(r.stdout.strip()) if r.stdout.strip() else ""
    if r.returncode or not top or os.path.realpath(top) == os.path.realpath(main):
        return None
    if not _git(top, "ls-files", "--", PLAN_DIR, OLD_PLAN_DIR).stdout.strip():
        return None
    project = config.load(cwd, quiet=True)["project"]  # the missing-file line is for the commands that need the file
    return top if project.get("default_branch_protected") is True and not project["docs_branch"] else None


def check_moved(cwd=None):
    """StateError when the documents are still under the former name alone: a new `.apex/` beside them would split the project's
    plans in two. `bin/apex` asks before every command that reads or makes plans (routes.PLANS), so the others work as ever."""
    root = plan_root(cwd)
    if not root.exists() and root.with_name(OLD_PLAN_DIR).is_dir():
        raise StateError("this project still keeps its documents in %s/; move them to %s/ first: pull, when that is already on its default "
                         "branch, else rename the folder" % (OLD_PLAN_DIR, PLAN_DIR))


def left_behind(top):
    """How many files git still tracks under the former name in the checkout `top`."""
    old = os.path.join(str(top), OLD_PLAN_DIR)
    return len([p for p in _git(old, "ls-files", "-z").stdout.split("\0") if p]) if os.path.isdir(old) else 0


def plan_root(cwd=None):
    """`<main checkout>/.apex`, from any folder of the main tree or of a linked worktree. Creates nothing. In the
    protected-default-branch variant (module docstring) it is the session worktree's `.apex`."""
    main = config.main_checkout(cwd)
    return Path(_protected_worktree(main, cwd) or main) / PLAN_DIR


def subprojects(root):
    """The subfolders of `<root>/subprojects/`, sorted; a file there is not a subproject."""
    return sorted(n for n in _dirs(os.path.join(str(root), "subprojects"), re.compile(r"[^.]")))


def scope_root(root, subproject=None):
    """`root`, or `root/subprojects/<name>`; the name is a single folder name, never a path."""
    if subproject is None:
        return Path(root)
    if not _NAME.match(subproject):
        raise StateError("bad subproject name %r: a single folder name of letters, digits, . _ -" % (subproject,))
    return Path(root) / "subprojects" / subproject


def milestones(scope):
    """The `vN` and `vN.M` folders of `<scope>/milestones/`, in version order (v2 before v10, v1.9 before v1.10 before v2)."""
    return sorted(_dirs(os.path.join(str(scope), "milestones"), _MILESTONE), key=_version)


def _version(name):
    """The numbers of a milestone name as a tuple: `v1.102` is (1, 102)."""
    return tuple(int(n) for n in name[1:].split("."))


def current_milestone(scope):
    """The highest milestone, or None."""
    found = milestones(scope)
    return found[-1] if found else None


def phases(scope, milestone):
    """The phase folders of a milestone, as Paths, in numeric tuple order. The pattern takes `NN-slug`, `NN.M-slug` and
    `NN.M.K-slug`: the last two only come from the 4.1 converter, but a milestone may hold them."""
    if not _MILESTONE.match(milestone):
        raise StateError("bad milestone name %r: vN or vN.M" % (milestone,))
    parent = Path(scope) / "milestones" / milestone / "phases"
    return [parent / n for n in sorted(_dirs(str(parent), _PHASE), key=_num_key)]


def heals(scope, milestone):
    """The heal folders of a milestone, as Paths, in numeric order."""
    parent = Path(scope) / "milestones" / milestone / "heal"
    return [parent / n for n in sorted(_dirs(str(parent), _PHASE), key=_num_key)]


def heal_open(heal_dir):
    """False when status.md says `Closed: <date>` directly under its title; a heal without the line, or without the file, is open."""
    try:
        return not _CLOSED_HEAL.match((Path(heal_dir) / "status.md").read_text(encoding="utf-8-sig", errors="replace"))
    except OSError:
        return True


def subphases(phase_dir):
    """The `NN.M-slug` folders inside a phase, as Paths, in numeric order (03.2 before 03.10)."""
    return [Path(phase_dir) / n for n in sorted(_dirs(str(phase_dir), _SUBPHASE), key=_num_key)]


def phase_paths(dir):
    """The files of a phase, a subphase or any working folder as Paths. Nothing is created."""
    d = Path(dir)
    return {"context": d / "context.md", "research": d / "research", "demo": d / "demo",
            "premortem": d / "premortem.md", "plan": d / "plan.md", "postmortem": d / "postmortem.md",
            "audit": d / "audit.tsv"}


def _doc(folder, stem):
    """`folder/<stem>.md`, or `folder/<STEM>.md` when only the upper-case file is there (a project not yet renamed); else
    the lowercase path, where a writer puts it."""
    low, up = Path(folder) / (stem + ".md"), Path(folder) / (stem.upper() + ".md")
    try:
        names = set(os.listdir(str(folder)))  # by name, not exists(): Windows and macOS find PROJECT.md as project.md too
    except OSError:
        names = set()
    return up if low.name not in names and up.name in names else low


def project_file(root):
    """The project document of a `.apex/` root or a subproject folder: `project.md`, else `PROJECT.md`."""
    return _doc(root, "project")


def milestone_file(milestone_dir):
    """The document of a `milestones/vN/` folder: `milestone.md`, else `MILESTONE.md`."""
    return _doc(milestone_dir, "milestone")


def _last(dir, kind, value):
    """`value(detail)` of the last row of `kind` in the folder's audit.tsv where it is not empty, or None."""
    rows = read_rows(os.path.join(str(dir), "audit.tsv"))
    return next((v for row in reversed(rows) if row.get("kind") == kind and (v := value(row.get("detail", "")))), None)


def last_stage(dir):
    """The target stage of the last `stage` row of the folder's audit.tsv (the first word of its detail), or None."""
    return _last(dir, "stage", lambda detail: detail.split(" ", 1)[0])


def author(dir):
    """The detail (`<email> <name>`) of the last `author` row of the folder's audit.tsv, or None: a phase made before authors
    were recorded, or by a clone with no git identity, belongs to anyone."""
    return _last(dir, "author", str.strip)


def _email(detail):
    return detail.split(" ", 1)[0]


def identity(cwd=None):
    """`<email> <name>` of the main checkout's git config, the person this session works as, or None when git has no
    `user.email` there that a row can hold. Authorship is a team's: `team_gate` asks only in one. Only the checkout's own configuration counts: an
    environment's GIT_AUTHOR_* does not."""
    main = config.main_checkout(cwd)
    email = _git(main, "config", "user.email").stdout.strip()
    if not email or re.search(r"[\x00-\x20\x7f-\x9f]", email):  # a space or a control character: the author row could not hold it as written
        return None
    return (email + " " + _git(main, "config", "user.name").stdout.strip()).strip()


def no_identity_line():
    return "this clone has no git identity: run `git config user.email YOUR_EMAIL` (and `git config user.name YOUR_NAME`) in the main checkout"


def mine(phase_dir, me):
    """The one predicate of who a phase belongs to. `me` is `identity()`, None (a team clone with no identity: only authorless phases
    are anyone's) or False (a project without `team`: every phase is anyone's)."""
    if me is False:
        return True
    a = author(phase_dir)
    return a is None or (me is not None and _email(a) == _email(me))


def _owner(p):
    """The phase folder whose author counts for `p`: a part has no author of its own."""
    return p.parent if _SUBPHASE.match(p.name) and _PHASE.match(p.parent.name) else p


def _refusal(phase_dir, me):
    a = author(phase_dir)
    if me is None:
        return "%s was made by %s and %s" % (phase_dir, a, no_identity_line()) if a else no_identity_line()
    return "%s was made by %s: `apex session attach --take %s` takes it over" % (phase_dir, a, shlex.quote(str(phase_dir)))


def _refuse_old_copy(phase):
    """With `project.docs_branch`, a branch made before the documents moved still tracks an old `.apex/`: what is written there is lost.
    A configuration that cannot be read refuses nothing: the row is worth more, and who needs the configuration says what is wrong."""
    path = Path(os.path.realpath(str(phase)))
    if PLAN_DIR not in path.parts or not path.is_dir():
        return
    try:
        root, on = os.path.join(config.main_checkout(str(path)), PLAN_DIR), config.docs_branch(str(path))
    except config.ConfigError:
        return
    if on and Path(os.path.realpath(root)) not in path.parents:
        raise StateError("%s is an old copy: the documents are on apex-docs, in %s: name the folder there" % (phase, root))


def subproject_of(phase_dir):
    """The subproject a phase folder, or a part of one, sits in (`.apex/subprojects/<name>/milestones/<m>/phases/<phase>`), or None at
    the root. Counted from the end, so a checkout that lies inside another `.apex` folder does not mislead it."""
    parts = _owner(Path(os.path.abspath(str(phase_dir)))).parts
    return parts[-5] if parts[-7:-5] == (PLAN_DIR, "subprojects") else None


def team_gate(cwd, action, phase=None, *, issue=None, take=False):
    """The one gate every path that makes, finds or binds a phase calls; returns `me` (`identity()`, or False in a project without
    `team`, which it answers before reading git config). `new` needs an issue key and a git identity. `find` refuses a phase
    that is not `mine`, naming its author and `--take`. `bind` is `find` with `take` allowed when there is an identity, and the
    taker's `author` row appended. With no `phase`, `find` and `bind` only give `me`, for the lists."""
    if phase is not None:  # append_audit asks too; a new part and a removed phase write no row
        _refuse_old_copy(phase)
    if not config.team(cwd):
        return False
    me = identity(cwd)
    if action == "new":
        if issue is None:
            raise StateError("this project is a team's: `apex phase new SLUG --issue KEY` names the issue whose number the phase takes")
        if me is None:
            raise StateError(no_identity_line())
        return me
    if phase is None:
        return me
    if take and action == "bind":
        if me is None:
            raise StateError(_refusal(phase, me))
        a = author(phase)
        if a is None or _email(a) != _email(me):
            append_audit(phase, "author", me)
        return me
    if not mine(phase, me):
        raise StateError(_refusal(phase, me))
    return me


def new_command(cwd=None):
    """The command that makes a phase, as the lines that suggest it spell it."""
    return "apex phase new SLUG --issue KEY" if config.team(cwd) else "apex phase new SLUG"


def open_phases(scope, me=False, milestone=None):
    """The phases of `milestone` (default: the current one) whose last stage is neither `closed` nor `cancelled` and that are `mine(p, me)`; a phase
    with no stage row yet (a new discuss) is open."""
    m = milestone or current_milestone(scope)
    return [] if m is None else [p for p in phases(scope, m) if last_stage(p) not in CLOSED_STAGES and mine(p, me)]


# ---- sessions -----------------------------------------------------------------------------------------------------

# The variable each harness sets to the id of its conversation, innermost first: agy's shell also inherits CLAUDE_CODE_SESSION_ID
# when agy runs in a Claude Code terminal (seen live, agy 1.5). agy's was probed live; Codex's is from its documentation, unproven live.
SESSION_VARS = (("agy", "ANTIGRAVITY_CONVERSATION_ID"), ("Codex", "CODEX_THREAD_ID"), ("Claude Code", "CLAUDE_CODE_SESSION_ID"))


def session_id(explicit=None):
    """`explicit`, else the first harness variable of SESSION_VARS that is set, else None. It becomes a file name, so a path-like id
    is refused."""
    sid = explicit if explicit is not None else next((os.environ[v] for _, v in SESSION_VARS if os.environ.get(v)), None)
    if sid is not None and not _NAME.match(sid):
        raise StateError("bad session id %r: letters, digits, . _ - only" % (sid,))
    return sid


def sessions_dir(cwd=None):
    """`<apex folder>/sessions` (`config.apex_dir`: ConfigError outside a repository), the same folder from every worktree and every
    nested repository of a workspace. Creates nothing."""
    return os.path.join(config.apex_dir(cwd), "sessions")


def read_session(cwd=None, session=None):
    """`{subproject, phase_dir}` of the session (phase_dir relative to the checkout that holds `.apex/`), or None when
    there is no session id or no file. The file lives in apex's one state folder, so every worktree reads the same one."""
    sid = session_id(session)
    if sid is None:
        return None
    path = os.path.join(sessions_dir(cwd), sid + ".json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    except (ValueError, OSError) as e:
        raise StateError("%s cannot be read (%s); delete it or run `apex session attach` again" % (path, e))
    if not isinstance(data, dict) or set(data) != {"subproject", "phase_dir"}:
        raise StateError("%s is not {subproject, phase_dir}; delete it or run `apex session attach` again" % path)
    if str(data["phase_dir"] or "").startswith(OLD_PLAN_DIR + "/"):  # bound before the folder got its name
        data["phase_dir"] = PLAN_DIR + data["phase_dir"][len(OLD_PLAN_DIR):]
    return data


def write_session(cwd=None, session=None, *, subproject=None, phase_dir=None, take=False):
    """Bind the session to a subproject (None: the root) and a phase folder (None: no phase). `phase_dir` is stored
    relative to the checkout that holds `.apex/` and must be inside it. Written to a temp file and renamed into place.
    Another person's phase is refused (`team_gate`); `take` binds it and appends the taker's `author` row, the hand-off."""
    sid = session_id(session)
    if sid is None:
        raise StateError("no session id: pass one or run inside %s" % ", ".join("%s (%s)" % hv for hv in reversed(SESSION_VARS)))
    if subproject is not None:
        scope_root("x", subproject)
    stored = None
    if phase_dir is not None:
        root = plan_root(cwd)
        full = os.path.normpath(os.path.join(str(root.parent), str(phase_dir)))
        if not full.startswith(str(root) + os.sep):
            raise StateError("%s is not inside %s" % (phase_dir, root))
        stored = os.path.relpath(full, str(root.parent)).replace(os.sep, "/")  # the session file reads the same on every OS
        team_gate(cwd, "bind", full, take=take)
    _put_session(sessions_dir(cwd), sid, subproject, stored)


def _put_session(d, sid, subproject, stored):
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, sid + ".json")
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"subproject": subproject, "phase_dir": stored}, f)
            f.write("\n")
        sysutil.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def resolve(cwd=None, session=None):
    """Where the session is: `{main_checkout, apex_dir, plan_root, subproject, milestone, phase_dir, subphases,
    candidates}`, every path a string, nothing written. `apex_dir` is where apex keeps its run files (`config.apex_dir`),
    the same from every worktree and every nested repository of the workspace. The subproject and the phase come from the session file;
    with no phase bound (or a bound one that is gone) the only open phase of the scope's current milestone is the
    phase, and with several or none `phase_dir` is None and `candidates` lists the open ones. Binding is the caller's."""
    main = config.main_checkout(cwd)
    root = plan_root(cwd)
    bound = read_session(cwd, session)
    subproject = bound["subproject"] if bound else None
    scope = scope_root(root, subproject)
    me = team_gate(cwd, "find")
    candidates = [str(p) for p in open_phases(scope, me)]
    phase, milestone = None, current_milestone(scope)
    if bound and bound["phase_dir"]:
        p = os.path.normpath(os.path.join(str(root.parent), bound["phase_dir"]))
        if os.path.isdir(p) and mine(p, me):  # a phase a teammate has taken since is no longer this session's
            phase, milestone = p, os.path.basename(os.path.dirname(os.path.dirname(p)))
    if phase is None and len(candidates) == 1:
        phase = candidates[0]
    return {"main_checkout": main, "apex_dir": config.apex_dir(cwd), "plan_root": str(root),
            "subproject": subproject, "milestone": milestone, "phase_dir": phase,
            "subphases": [str(p) for p in subphases(phase)] if phase else [],
            "candidates": candidates}


_FOLDER = re.compile(r"(subprojects/[^/]+/)?milestones/v\d+(\.\d+)?/phases/\d+(\.\d+)*-[^/]+(/\d+\.\d+-[^/]+)?\Z")  # a phase folder or a part folder, under .apex/
_NUMBER = re.compile(r"\d+(\.\d+)?\Z")
FIND_FORMS = "a milestone and a phase number, as in `v1 --phase 8.1` (`.1` only for a part); nothing is the bound phase"


def _open_list(scope, milestone, me=False):
    """The open phases of `milestone` as a line; `me` as in `open_phases`: in a team project only this person's."""
    rows = ["%s/%s [%s]" % (milestone, p.name, last_stage(p) or "no stage") for p in open_phases(scope, me, milestone)]
    return "; ".join(rows) if rows else "no open phase"


def find_phase(query, cwd=None, session=None):
    """The phase or part folders (Paths, one when it is unambiguous) that `query` names, in the session's scope (its bound
    subproject, else the root). `query` is a list of words, as typed: nothing (the bound phase, else the only open one), `vM --phase N`
    (shown; `vM N` is read too: phase N of milestone vM, `vM` as `v1` or `v1.102`, `V1` read as `v1`; N compared as an integer, so `3` and `03` agree), `vM --phase N.K`
    (the part `N.K-*` inside phase N), or one path of a phase or part folder (what a skill passes another). The milestone is
    always named, even with one milestone: a bare `N` is refused with the form to type. Part of a slug is no form.
    StateError says what failed and what would work."""
    root = plan_root(cwd)
    bound = read_session(cwd, session)
    scope = scope_root(root, bound["subproject"] if bound else None)
    me = team_gate(cwd, "find")  # a team's find offers and resolves this person's phases only
    if len(query) == 1 and (os.sep in query[0] or "/" in query[0] or os.path.isdir(query[0])):
        p = os.path.abspath(query[0])
        rel = os.path.relpath(p, str(root)).replace(os.sep, "/")
        if rel.startswith("..") or not _FOLDER.match(rel) or not os.path.isdir(p):
            raise StateError("%s is not a phase or part folder of %s (%s)" % (p, root, FIND_FORMS))
        check_names(p)
        team_gate(cwd, "find", _owner(Path(p)))
        return [Path(p)]
    words = [w for w in " ".join(query).split() if w != "--phase"]  # `v1 --phase 8` is the form shown; `v1 8` is read too
    if not words:
        found = resolve(cwd, session)["phase_dir"]
        if found:
            return [Path(found)]
        if bound and bound["phase_dir"] and os.path.isdir(os.path.join(str(root.parent), bound["phase_dir"])):
            team_gate(cwd, "find", os.path.join(str(root.parent), bound["phase_dir"]))  # bound, but taken by a teammate: says who
        raise StateError("no phase is bound to this session and %s (name one: %s)" % (_open_list(scope, current_milestone(scope), me), FIND_FORMS))
    milestone = None
    if _MILESTONE.match(words[0].lower()):
        milestone, words = words[0].lower(), words[1:]
    if len(words) != 1 or not _NUMBER.match(words[0]):
        raise StateError("%r is not a phase: a slug is not a phase number. Use %s" % (" ".join(query), FIND_FORMS))
    if milestone is None:  # one form: the milestone is always typed, even with a single milestone
        current = current_milestone(scope)
        raise StateError("name the milestone too, as in `%s --phase %s`; open: %s" % (current, words[0], _open_list(scope, current, me)) if current
                         else "no phase %s: %s has no milestone" % (words[0], scope))
    if milestone not in milestones(scope):
        raise StateError("no milestone %s in %s (it has %s)" % (milestone, scope, ", ".join(milestones(scope)) or "none"))
    number = tuple(int(n) for n in words[0].split("."))
    pool = phases(scope, milestone)
    if len(number) == 2:  # N.K: the part inside phase N
        pool = [part for p in pool if _num_key(p.name)[0] == number[:1] for part in subphases(p)]
    found = [p for p in pool if _num_key(p.name)[0] == number]
    if not found:
        raise StateError("no phase %s in %s; open: %s" % (words[0], milestone, _open_list(scope, milestone, me)))
    for p in found:
        team_gate(cwd, "find", _owner(p))
    return found


_PART = re.compile(r"(?:^|\s)part (\d+)(?:\s|$)")
_BRANCH = re.compile(r"(?:^|\s)branch (\S+)")


def summary(resolved, cwd=None):
    """What a status chip shows, for a `resolve()` result: `{project, stage, part, parts, branch, part_stages}`. `project` is the
    `project.name` of `.claude/apex.json`, None where that file is missing or cannot be read. With no phase the rest is None.
    The stage rows read are the phase's and each subphase's (parts running in parallel write their own), oldest `date` first,
    the phase's before the subphases' on a tie. `stage` is the target of the last row, or of the phase's own last row when that one is an end. `part` is N of the last row whose detail
    says `part <N>`, `parts` the phase's subphases or 1, and both are None while no row names a part. `branch` is B of the last
    row that says `branch <B>`, else None. `part_stages` is `[{part, stage, branch}]`, one per part named, in part order, each
    with the stage of its last row and the branch of its last row that names one; None while no row names a part."""
    try:
        cfg = config.load(cwd, quiet=True)
    except config.ConfigError:  # a broken apex.json must not stop `apex session`, which never read it before
        cfg = {}
    out = {"project": cfg["project"]["name"] if cfg.get("_source") else None,
           "stage": None, "part": None, "parts": None, "branch": None, "part_stages": None}
    phase = resolved.get("phase_dir")
    if not phase:
        return out
    rows = []
    for d in [phase] + [str(s) for s in subphases(phase)]:
        rows += [r for r in read_rows(os.path.join(d, "audit.tsv")) if r.get("kind") == "stage"]
    rows.sort(key=lambda r: r.get("date", ""))
    by_part = {}
    for row in rows:
        detail = row.get("detail", "")
        out["stage"] = detail.split(" ", 1)[0] or out["stage"]
        part, branch = _PART.search(detail), _BRANCH.search(detail)
        if part:
            n = int(part.group(1))
            out["part"], out["parts"] = n, len(resolved.get("subphases") or []) or 1
            by_part.setdefault(n, {"part": n, "stage": None, "branch": None})["stage"] = out["stage"]
        if branch:
            out["branch"] = branch.group(1)
            if part:
                by_part[n]["branch"] = branch.group(1)
    out["part_stages"] = [by_part[n] for n in sorted(by_part)] or None
    ended = last_stage(phase)
    if ended in CLOSED_STAGES:  # a part's run can end after the phase was closed, and its row is the later one
        out["stage"] = ended
    return out


# ---- TSV ----------------------------------------------------------------------------------------------------------

def _clean(v):
    """One cell: None is empty; tab, newline and CR become a space."""
    return "" if v is None else re.sub(r"[\t\r\n]", " ", str(v))


def append_row(path, columns, values):
    """Add one row, with the header first when the file is new or empty. `values` is a sequence in column order. The row goes in one `os.write` on an O_APPEND descriptor, so a concurrent writer cannot split it. An
    existing file with another header is refused. Two writers each creating the same new file at the same moment can
    both write the header: a folder's TSVs are created with their header when the folder is made."""
    path, cols = str(path), tuple(columns)
    if len(values) != len(cols):
        raise StateError("%s: %d values for %d columns" % (path, len(values), len(cols)))
    header = "\t".join(cols)
    try:
        with open(path, "rb") as f:
            first = f.readline().decode("utf-8", "replace").rstrip("\r\n")
    except FileNotFoundError:
        first = ""
    except OSError as e:
        raise StateError("%s cannot be read (%s)" % (path, e.strerror))
    if first and first != header:
        raise StateError("%s has the header %r, not %r" % (path, first, header))
    if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
        raise StateError("%s: the folder does not exist" % path)
    line = "\t".join(_clean(v) for v in values) + "\n"
    try:
        fd = sysutil.open_append(path)
    except OSError as e:
        raise StateError("%s cannot be written (%s)" % (path, e.strerror))
    try:
        data = ((header + "\n" if os.fstat(fd).st_size == 0 else "") + line).encode("utf-8")
        if os.write(fd, data) != len(data):
            raise StateError("%s: the row was cut short" % path)
    finally:
        os.close(fd)


def audit_rows(dir, kind=None, last=0):
    """The rows of `<dir>/audit.tsv` (only those of `kind` when given; the last `last` when above 0), oldest first; StateError when the
    folder has none."""
    path = os.path.join(str(dir), "audit.tsv")
    if not os.path.isfile(path):
        raise StateError("%s does not exist" % path)
    rows = [r for r in read_rows(path) if kind is None or r.get("kind") == kind]
    return rows[-last:] if last > 0 else rows


def read_rows(path):
    """The rows of a TSV as dicts by header column; [] when the file is missing or empty. A byte that is not UTF-8 and a control
    character in a cell are each returned as U+FFFD."""
    try:
        with open(str(path), encoding="utf-8", errors="replace", newline="") as f:
            lines = f.read().split("\n")
    except FileNotFoundError:
        return []
    lines = [_CONTROL.sub("\ufffd", ln[:-1] if ln.endswith("\r") else ln) for ln in lines]  # a CRLF checkout reads like an LF one
    cols = lines[0].split("\t") if lines and lines[0] else []
    rows = []
    for line in lines[1:]:
        if line:
            cells = line.split("\t")
            rows.append(dict(zip(cols, cells + [""] * (len(cols) - len(cells)))))
    return rows


def append_audit(dir, kind, detail="", rc="", sha=None, cwd=None):
    """Add a row to `<dir>/audit.tsv`: the one writer of that file. `kind` is in AUDIT_KINDS. A `stage` row's detail starts
    with the target stage (`^[a-z][a-z-]*$`; whether the transition is legal is for the caller to check) and, with no `sha`,
    gets the HEAD of `cwd` (default: the current folder) now. `evidence` needs a `sha`. Everything is checked before the
    file is touched."""
    _refuse_old_copy(dir)
    if kind not in AUDIT_KINDS:
        raise StateError("kind %r is not one of %s" % (kind, ", ".join(AUDIT_KINDS)))
    detail = "" if detail is None else str(detail)
    if kind == "stage":
        if not _STAGE_WORD.match(detail):
            raise StateError("a stage row's detail starts with the target stage (lower-case letters and -), got %r" % detail)
        if sha is None:
            r = _git(os.getcwd() if cwd is None else cwd, "rev-parse", "HEAD")
            if r.returncode or not r.stdout.strip():
                raise StateError("cannot read HEAD of %s for the stage row: %s" % (cwd or os.getcwd(), r.stderr.strip() or "no output"))
            sha = r.stdout.strip()
    elif kind == "evidence" and (sha is None or not str(sha).strip()):
        raise StateError("an evidence row needs the sha it ran against")
    elif kind == "author" and not detail.strip():
        raise StateError("an author row needs `<email> <name>`")
    append_row(os.path.join(str(dir), "audit.tsv"), AUDIT_COLUMNS, [_now(), kind, "" if sha is None else sha, detail, rc])


# ---- creating, cancelling and checking ----------------------------------------------------------------------------

def _read_template(name):
    """A template of `templates/` (`phase/plan.md`, ...) as text, without its leading `<!-- referent ...` or
    `<!-- copied-from ...` line: that line says where the template came from, not what a real document says."""
    path = _TEMPLATES / name
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise StateError("the template %s cannot be read (%s): the framework's templates/ folder is incomplete" % (path, e.strerror))
    return "".join(l for l in text.splitlines(True) if not _TEMPLATE_NOTE.match(l))


def _check_slug(slug):
    if not isinstance(slug, str) or not _SLUG.match(slug):
        raise StateError("bad slug %r: lower-case letters and digits, words joined by single hyphens" % (slug,))


def _new_tsv(path, columns):
    """A TSV made with its header, so that a writer never has to. `x`: an existing file is an error, not overwritten."""
    with open(str(path), "x", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(columns) + "\n")


def _write_new(path, text):
    with open(str(path), "x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _numbers(parent, subphases):
    """The numbers the folders of `parent` use: the first number of each `NN-slug` phase, the last of each `NN.M-slug`."""
    found = _dirs(str(parent), _SUBPHASE if subphases else _PHASE)
    return [int(re.match(r"\d+(\.\d+)*", n).group(0).split(".")[-1 if subphases else 0]) for n in found]


@contextlib.contextmanager
def _number_lock(cwd):
    """Makes a look at the folder numbers in use and the mkdir of the next one step; an OSError of the lock or of the block is a StateError."""
    held = config.apex_dir(cwd)  # of the folder the command runs in: `.apex/` may be a link to a folder outside git
    path = os.path.join(held, "number.lock")
    try:
        os.makedirs(held, exist_ok=True)
        with sysutil.lock(path):
            yield
    except OSError as e:
        raise StateError("cannot make the next folder under the lock %s (%s)" % (path, e))


def _claim(cwd, parent, make_name, subphases=False):
    """`os.mkdir` the folder `make_name(n)`, n the highest number in use plus one, under `_number_lock`. The mkdir
    creates or fails, it never shares: a name that is taken all the same is passed over for the next number."""
    with _number_lock(cwd):
        os.makedirs(str(parent), exist_ok=True)
        first = max(_numbers(parent, subphases), default=0) + 1
        for n in range(first, first + 1000):
            d = Path(parent) / make_name(n)
            try:
                os.mkdir(str(d))
                return d
            except FileExistsError:
                continue
    raise StateError("no free number in %s after 1000 tries" % parent)


def _check_phase_dir(phase_dir, what):
    """`phase_dir` as a Path, if it is an existing, non-linked phase folder of a `.apex/` tree; else StateError."""
    p = os.path.abspath(str(phase_dir))
    if not _PHASE_PATH.search(p.replace(os.sep, "/")):
        raise StateError("%s is not a phase folder (.apex/milestones/vN/phases/NN-slug): %s refused" % (phase_dir, what))
    check_names(p)
    if os.path.islink(p) or getattr(os.path, "isjunction", lambda _: False)(p) or not os.path.isdir(p):
        raise StateError("%s is not an existing phase folder: %s refused" % (phase_dir, what))
    expected = os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))
    if os.path.normcase(os.path.realpath(p)) != os.path.normcase(expected):
        raise StateError("%s is not an existing phase folder: %s refused" % (phase_dir, what))
    return Path(p)


def new_milestone(scope, name=None):
    """Make `<scope>/milestones/vN/` with its milestone.md and return it. `name` is `vN` or `vN.M`, default the next whole number after
    the highest (v1 in an empty scope); one that exists is refused. `scope` is `.apex` or `.apex/subprojects/<name>`; a missing
    `.apex/` is made with its project.md."""
    scope = Path(scope)
    if name is not None and not _MILESTONE.match(name):
        raise StateError("bad milestone name %r: vN or vN.M" % (name,))
    project, text = _read_template("project.md"), _read_template("milestone.md")  # both, before any folder
    root = scope if scope.name == PLAN_DIR else scope.parents[1]
    try:
        os.makedirs(str(root))
    except FileExistsError:  # there already, or another session made it first and writes project.md
        pass
    else:
        _write_new(root / "project.md", project)
    if name is None:
        name = "v%d" % (max((_version(m)[0] for m in milestones(scope)), default=0) + 1)
    d = scope / "milestones" / name
    os.makedirs(str(d.parent), exist_ok=True)
    try:
        os.mkdir(str(d))
    except FileExistsError:
        raise StateError("milestone %s already exists in %s" % (name, scope))
    _write_new(d / "milestone.md", text.replace("<vN>", name))
    return d


def _place(scope, milestone):
    """The folder of `milestone`, or else of the scope's highest one, for a new phase or heal. A scope with none gets v1, and what is
    missing above it; a named one that does not exist is refused, with nothing made."""
    m = milestone or current_milestone(scope)
    if m is None:
        try:
            return new_milestone(scope, "v1")  # named: the scope had none a moment ago, and a rival's v1 must not make this a v2
        except StateError:  # a session that began at the same moment made v1 first
            m = current_milestone(scope)
            if m is None:
                raise
    elif not (scope / "milestones" / m).is_dir():
        raise StateError("milestone %s does not exist in %s: `apex milestone new %s%s` makes it"
                         % (m, scope, m, "" if scope.name == PLAN_DIR else " --subproject " + scope.name))
    return scope / "milestones" / m


def new_phase(slug, subproject=None, milestone=None, cwd=None, session=None, issue=None):
    """Make the next phase folder `NN-slug` of the scope's milestone, with `context.md` and the header of
    `audit.tsv`, and bind the session to it (when there is a session id). Returns the folder.
    Missing pieces are made: `.apex/` with project.md, the subproject folder, milestone v1. The scope is `subproject`, or
    else the one the session is bound to, or else the root: a forgotten argument never drops a session out of its
    subproject. `milestone` defaults to the highest and must exist. `issue` (`42`, `#42` or `VIT-42`) gives the folder the issue's number
    (`42-slug`) and is refused when that number is taken, never moved on to the next; in a `project.team` project it is
    required, so that two people's phases never meet on one number."""
    _check_slug(slug)
    if issue is not None and not _ISSUE.match(issue):
        raise StateError("bad issue key %r: %s" % (issue, ISSUE_FORMS))
    me = team_gate(cwd, "new", issue=issue)
    if milestone is not None and not _MILESTONE.match(milestone):
        raise StateError("bad milestone name %r: vN or vN.M" % (milestone,))
    bound = read_session(cwd, session)
    if subproject is None and bound:
        subproject = bound["subproject"]
    text = _read_template("phase/context.md")  # before any folder
    parent = _place(scope_root(plan_root(cwd), subproject), milestone) / "phases"
    if issue is None:
        d = _claim(cwd, parent, lambda n: "%02d-%s" % (n, slug))
    else:
        n = int(_ISSUE.match(issue).group(1))
        d = parent / ("%02d-%s" % (n, slug))
        with _number_lock(cwd):
            os.makedirs(str(parent), exist_ok=True)
            if n in _numbers(parent, False):
                raise StateError("%s already has a phase numbered %d: %s is taken" % (parent, n, issue))
            try:
                os.mkdir(str(d))  # creates or fails: a name taken by what `_numbers` does not count
            except FileExistsError:
                raise StateError("%s already has a phase numbered %d: %s is taken" % (parent, n, issue))
    _write_new(d / "context.md", text.replace("<phase folder name>", d.name))
    _new_tsv(d / "audit.tsv", AUDIT_COLUMNS)
    if me:
        append_audit(d, "author", me + (" " + issue if issue else ""))
    if session_id(session) is not None:
        write_session(cwd, session, subproject=subproject, phase_dir=d)
    return d


def new_heal(slug, subproject=None, milestone=None, cwd=None, session=None):
    """Make the next heal folder `NN-slug` of the scope's milestone, with `plan.md` and `status.md`, and return it. A heal
    is no phase: its number counts the folders of `heal/` only, and the session is not bound to it. The scope is chosen as
    `new_phase` chooses it, and the missing pieces are made as it makes them, so a heal can be the first thing in a project."""
    _check_slug(slug)
    if milestone is not None and not _MILESTONE.match(milestone):
        raise StateError("bad milestone name %r: vN or vN.M" % (milestone,))
    bound = read_session(cwd, session)
    if subproject is None and bound:
        subproject = bound["subproject"]
    texts = {n: _read_template(n) for n in ("heal/plan.md", "heal/status.md")}  # both, before any folder
    parent = _place(scope_root(plan_root(cwd), subproject), milestone) / "heal"
    d = _claim(cwd, parent, lambda n: "%02d-%s" % (n, slug))
    _write_new(d / "plan.md", texts["heal/plan.md"].replace("<heal folder name>", d.name))
    _write_new(d / "status.md", texts["heal/status.md"].replace("<heal folder name>", d.name))
    return d


def new_subphase(phase_dir, slug):
    """Make `<phase>/<NN>.<M>-<slug>/` with the next M, a `plan.md` for its internal plans and the header of its
    `audit.tsv`; returns it. Only a phase folder `NN-slug` takes subphases (not a converted `NN.M-slug`)."""
    _check_slug(slug)
    phase = _check_phase_dir(phase_dir, "new subphase")
    team_gate(str(phase), "find", str(phase))  # a teammate's phase takes no part from this person: the refusal names the author and `--take`
    nn = re.match(r"\d+", phase.name)
    if not re.match(r"\d+-", phase.name):
        raise StateError("%s is a converted NN.M phase: it takes no subphases" % phase)
    text = _read_template("phase/plan.md")
    d = _claim(str(phase), phase, lambda m: "%s.%d-%s" % (nn.group(0), m, slug), True)
    _write_new(d / "plan.md", text)
    _new_tsv(d / "audit.tsv", AUDIT_COLUMNS)
    return d


def cancel_phase(phase_dir):
    """Delete a phase folder whose discuss was cancelled, and nothing else, and unbind the sessions that pointed to it
    (their subproject stays). Refused, with nothing deleted, when the folder is not a phase of a `.apex/` tree, is a link,
    or holds `premortem.md` or `plan.md`: the discuss closed, and the record is kept."""
    phase = _check_phase_dir(phase_dir, "cancel")
    team_gate(str(phase), "find", str(phase))  # a teammate's phase is not this person's to delete: the refusal names the author and `--take`
    for f in ("premortem.md", "plan.md"):
        if (phase / f).exists():
            raise StateError("%s holds %s: the discuss already closed, so the phase is kept, not cancelled" % (phase, f))
    stored = _PHASE_PATH.search(str(phase).replace(os.sep, "/")).group(0).lstrip("/")  # as `write_session` wrote it
    sessions = sessions_dir(str(phase))
    shutil.rmtree(str(phase))
    try:
        names = sorted(os.listdir(sessions))
    except OSError:
        return
    for n in names:
        if not n.endswith(".json"):
            continue
        try:
            with open(os.path.join(sessions, n), encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("phase_dir") == stored:
            _put_session(sessions, n[:-5], data.get("subproject"), None)
