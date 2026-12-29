"""Make the worktrees of a phase, the only maker of them: apex worktree phase --phase DIR; and the seat of a second model's critique:
apex worktree seat --phase DIR --step premortem|postmortem, apex worktree remove --path P.

One worktree per distinct repository the phase's parts work in (`part_repos` of `apex session --json`; the workspace itself when the project has no
`project.repos`), each on the phase branch `apex/[<subproject>/]<milestone>-<phase>` from the repository's default branch (the local one, else origin's), or from `origin/<branch>` when the clone knows that one and no local branch of the name (nothing is fetched). With `orca` on PATH Orca makes the worktree (`--name`, `--branch`, `--base-branch`, `--no-parent`, `--setup skip`),
and its answer is the truth: path and id are Orca's, and an answer on another branch than the one asked (a taken branch comes back renamed) is removed
and refused. Without `orca` it is the git worktree under `<main>/.claude/worktrees/`. A repository whose branch is already checked out somewhere is
left as it is and reported, so a second call makes nothing; a repository that fails stops the command and leaves the ones already made, which the
next call finds.

Prints one JSON line `{path, branch, id}` per repository, `id` null for a git worktree. Exit 0 done, 1 refused or Orca failed (one line on stderr,
nothing made for the repository that failed), 2 usage or no usable configuration.

`seat` makes a worktree for a read-only critique worker through spawn, never in the main checkout: at the default branch's head, a child of the worktree
that holds the phase branch (a top-level row `<milestone>-<phase>-<step>` when none does yet), prepared as a worker's (role `pre-mortem` or `post-mortem`),
and saves the guard's snapshot of the shared git setup, with the HEAD and the seat's branch, under `<apex dir>/seats/` (keyed by the seat's real path; that folder is in the shared `.git`, outside the seat's own git dir, so not where a worker looks, but not out of reach: the guard
detects a change to the shared setup, it does not prevent one by a seat it cannot confine). Prints `{path, branch, id}`. `remove` compares
that snapshot first: a change to the shared git setup exits 3 naming it, a stray file or a moved HEAD exits 1 naming it, and either keeps the worktree; a
clean seat is removed with the branch it was made on (exit 0), as is one whose folder is already gone, registration included (a note says what stays). Exit 1 too for a folder that is no seat or that Orca refuses to remove.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from apex import config, state, sysutil
from apex.commands import state as phases
from apex.core import verify
from apex.execute import guard, orca, spawn
from apex.execute.base import WaveError, git, out, toplevel

PROG = "apex worktree"
ROLES = {"premortem": "pre-mortem", "postmortem": "post-mortem"}


class Changed(Exception):
    """The shared git setup changed under a seat: exit 3."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("%s: %s (%s --help)\n" % (self.prog, message.replace("\n", " "), self.prog))
        sys.exit(2)


def _baseline(main, path):
    """Where the baseline of the seat at `path` is kept: under the main checkout's apex folder (`<git common dir>/apex`: inside the shared `.git`, but outside the seat's own git dir, so
    not where a seat looks), never in the seat's own git dir (inside `.git/worktrees/`, which the watched seat can rewrite). A seat that can write anywhere in the shared
    `.git` can still reach it: the guard detects, it does not prevent. Keyed by the seat's real path."""
    return os.path.join(config.apex_dir(main), "seats", "%s-%s.json" % (os.path.basename(path), hashlib.sha1(path.encode("utf-8")).hexdigest()[:12]))


def _phase(path):
    """What `part_repos` reads of the phase folder `path`, as `state.resolve` gives it for a bound phase."""
    p = os.path.abspath(path)
    if os.path.basename(os.path.dirname(p)) != "phases":
        raise state.StateError("%s is not a phase folder" % path)
    state.find_phase([p])  # refuses a folder outside the plan or of another teammate
    return {"main_checkout": config.main_checkout(), "phase_dir": p, "milestone": os.path.basename(os.path.dirname(os.path.dirname(p))),
            "subproject": state.subproject_of(p), "subphases": [str(x) for x in state.subphases(Path(p))]}


def _start(repo, name):
    """The full ref a worktree starts from for the default branch `name`: the local one, which may hold commits not pushed yet, else origin's."""
    local = "refs/heads/" + name
    return local if git(repo, "rev-parse", "--verify", "--quiet", local + "^{commit}").returncode == 0 else "refs/remotes/origin/" + name


def _made(repo, entry, name, branch, comment):
    """Make the worktree of one repository: its `{path, branch, id}`. A failure leaves no branch behind that was not there."""
    had = git(repo, "show-ref", "--verify", "--quiet", "refs/heads/" + branch).returncode == 0
    try:
        return _add(repo, entry, name, branch, comment, had)
    except Exception:
        if not had:  # the next call would check it out as it is, however far origin has moved
            git(repo, "branch", "-q", "-D", branch)
        raise


def _add(repo, entry, name, branch, comment, exists):
    base = _start(repo, entry["default_branch"])
    pushed = "refs/remotes/origin/" + branch
    if not exists and git(repo, "show-ref", "--verify", "--quiet", pushed).returncode == 0:  # begun in another clone: never made again from the default branch
        r = git(repo, "branch", "-q", branch, pushed)
        if r.returncode:
            raise WaveError("git branch %s failed: %s" % (branch, r.stderr.strip()))
        exists = True
    if sysutil.find_program("orca") is not None:  # a branch that exists is checked out by Orca as it is, never renamed (orca-probe.md step 4)
        orca.ensure_repo(repo)
        row = orca.worktree_create(repo, name, base, comment, branch)
        got = row.get("branch")
        got = got[len("refs/heads/"):] if isinstance(got, str) and got.startswith("refs/heads/") else got
        if got != branch:
            try:
                orca.worktree_rm(row["id"])
            except orca.OrcaError as e:
                raise WaveError("Orca made %s on branch %s, not %s, and it could not be removed: %s" % (row["path"], got, branch, e))
            raise WaveError("Orca made the worktree on branch %s, not %s (taken?): removed" % (got, branch))
        return {"path": os.path.realpath(row["path"]), "branch": branch, "id": row["id"]}
    path = entry["worktree"]
    r = git(repo, "worktree", "add", "-q", *([path, branch] if exists else ["--no-track", "-b", branch, path, base]))
    if r.returncode:
        raise WaveError("git worktree add %s failed: %s" % (path, r.stderr.strip()))
    return {"path": os.path.realpath(path), "branch": branch, "id": None}


def _id_of(path):
    """Orca's id of the worktree at `path`, None when Orca is not on PATH or does not list it."""
    if sysutil.find_program("orca") is None:
        return None
    for row in orca.worktree_list():
        if isinstance(row, dict) and isinstance(row.get("path"), str) and os.path.realpath(row["path"]) == path:
            return row.get("id")
    return None


def cmd_phase(a):
    r = _phase(a.phase)
    branch = phases.phase_branch(r)
    entries = phases.part_repos(r, always=True)
    seen, rows = set(), []
    for e in entries:
        if e["path"] is None:
            raise WaveError("the plan names the repository %s, which project.repos lacks" % e["name"])
        top = toplevel(e["path"])
        if not top or not os.path.samefile(top, e["path"]):  # git answers for the repository around a plain folder
            raise WaveError("%s, the folder of project.repos.%s, is no git repository of its own: clone the repository there" % (e["path"], e["name"]))
        if e["default_branch"] is None:
            field = "project.repos.%s.default_branch" % e["name"] if e["name"] else "project.default_branch"
            raise WaveError("the default branch of %s is not known: set %s in .claude/apex.json" % (e["path"], field))
        if e["path"] in seen:
            continue
        seen.add(e["path"])
        held = phases.branch_holder(e["path"], branch)
        if held:
            rows.append({"path": held, "branch": branch, "id": _id_of(held)})
        else:
            rows.append(_made(e["path"], e, phases.worktree_name(r, e["name"]), branch, "apex phase %s" % os.path.basename(r["phase_dir"])))
    for row in rows:
        print(json.dumps(row))
    return 0


def cmd_seat(a):
    r = _phase(a.phase)
    main = r["main_checkout"]
    cfg = config.load(main, quiet=True)
    named = cfg["project"].get("default_branch")
    names = sorted(verify.default_names(main, cfg), key=lambda n: (n != named, n))  # the configured one first
    base = next((r for r in (_start(main, n) for n in names) if git(main, "rev-parse", "--verify", "--quiet", r + "^{commit}").returncode == 0), None)
    if base is None:
        raise WaveError("no default branch of %s exists (looked for %s)" % (main, ", ".join(names)))
    branch = phases.phase_branch(r)
    holder = phases.branch_holder(main, branch)
    if sysutil.find_program("orca") is not None:
        orca.ensure_repo(main)
    parent = holder if holder and holder != os.path.realpath(main) and _id_of(holder) else None  # a holder Orca does not list (a legacy worktree) cannot be a parent
    step = "%s-%s" % (phases.worktree_name(r, None), a.step)
    st = {"worktrees": []}
    rec = spawn.create(st, lambda: None, main=main, repo=main, run="seat", name=step, sha=base, branch=None, role=ROLES[a.step], unit=a.step,
                       comment="apex %s of %s" % (a.step, os.path.basename(r["phase_dir"])), parent=parent)
    try:
        orca.prepare_worker(main, rec["path"], ROLES[a.step], "seat", a.step)
        snap = guard.snapshot(main, "refs/heads/" + branch, ["refs/heads/" + n for n in names])
        keep = _baseline(main, os.path.realpath(rec["path"]))
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        with open(keep, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"head": out(rec["path"], "rev-parse", "HEAD"), "snapshot": snap, "branch": rec["branch"]}, f)
    except (WaveError, OSError) as e:
        try:
            spawn.remove(rec, main)
        except WaveError as again:
            raise WaveError("%s; the seat %s could not be removed: %s" % (e, rec["path"], again))
        raise WaveError("%s: the seat was removed" % e)
    print(json.dumps({"path": rec["path"], "branch": rec["branch"], "id": rec["id"]}))
    return 0


def cmd_remove(a):
    path = os.path.realpath(a.path)
    main = config.main_checkout()  # never taken from the baseline file: a relative core.hooksPath resolves against each worktree's own root, and the repository acted on is this one
    keep = _baseline(main, path)
    try:  # the file is one the seat can reach: anything in it that is not as written is no baseline
        with open(keep, encoding="utf-8") as f:
            saved = json.load(f)
        head, branch = saved["head"], saved["branch"]
        if not isinstance(head, str) or not isinstance(branch, (str, type(None))) or not (branch or "").isprintable():
            raise TypeError
        changes = guard.compare(main, saved["snapshot"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise WaveError("%s is not a seat made by `apex worktree seat` (no baseline for it under %s)" % (a.path, os.path.dirname(keep)))
    if changes:
        raise Changed("the shared git setup changed while the seat %s lived: %s; the worktree is kept" % (path, "; ".join(changes)))
    there = os.path.isdir(path)
    left = guard.stray(path, head, untracked=True) if there else []
    if left:
        raise WaveError("the seat %s is read-only and left %s; the worktree is kept" % (path, ", ".join(left)))
    wid, notes = _id_of(path), []
    if not there:  # spawn.remove passes a missing folder by, and its registration would bar the next seat of this step
        try:
            if wid:
                orca.worktree_rm(wid)
            else:
                r = git(main, "worktree", "remove", path)
                if r.returncode:
                    notes.append("git worktree remove %s: %s" % (path, r.stderr.strip()))
        except orca.OrcaError as e:
            notes.append("Orca still lists %s: %s" % (path, e))
    own = branch if branch and branch.rsplit("/", 1)[-1] == os.path.basename(path) else None  # Orca names a seat's branch after its folder
    notes += spawn.remove({"path": path, "branch": own, "id": wid}, main)
    os.remove(keep)
    print(json.dumps({"removed": path, "notes": notes}))
    return 0


def main(argv):
    p = _Parser(prog="apex worktree", description=__doc__.strip().splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True, metavar="subcommand")
    sp = sub.add_parser("phase", help="make the worktree of each repository of a phase", prog="apex worktree phase")
    sp.add_argument("--phase", required=True, help="the phase folder")
    sp.set_defaults(fn=cmd_phase)
    se = sub.add_parser("seat", help="make the worktree of a second model's pre-mortem or post-mortem", prog="apex worktree seat")
    se.add_argument("--phase", required=True, help="the phase folder")
    se.add_argument("--step", required=True, choices=sorted(ROLES), help="the step the seat serves")
    se.set_defaults(fn=cmd_seat)
    rm = sub.add_parser("remove", help="remove a seat if the shared git setup is unchanged and it is clean", prog="apex worktree remove")
    rm.add_argument("--path", required=True, help="the path `apex worktree seat` printed")
    rm.set_defaults(fn=cmd_remove)
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return e.code or 0
    try:
        return a.fn(a)
    except (state.StateError, WaveError) as e:
        sys.stderr.write("%s: %s\n" % (PROG, str(e).replace("\n", " ")))
        return 1
    except Changed as e:
        sys.stderr.write("%s: %s\n" % (PROG, str(e).replace("\n", " ")))
        return 3
    except config.ConfigError as e:
        sys.stderr.write("%s: %s\n" % (PROG, str(e).replace("\n", " ")))
        return 2
