#!/usr/bin/env python3
"""apex on Windows from any shell: the `apex.cmd` entry, the apex commands that replace POSIX pipelines, and the shell a
check runs in (Git's bash, never the WSL launcher, with MSYS_NO_PATHCONV=1 so an argument such as `/c/x` reaches the program as
written).

Seen red on Windows 11 before the change:
  FAIL: bin/apex.cmd exists
  FAIL: a check's argument /c/x reaches the program as written: got 'C:/x', want '/c/x'
  FAIL: with only Git's cmd folder on PATH the check shell is Git's bash: got '/bin/sh'
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex import state, sysutil  # noqa: E402
from apex.commands import state as state_command  # noqa: E402
from apex.core import verify  # noqa: E402

WINDOWS = os.name == "nt"
s = helpers.Suite()

# ---- the entry -------------------------------------------------------------------------------------------------------
cmd = os.path.join(helpers.ROOT, "bin", "apex.cmd")
s.ok("bin/apex.cmd exists", os.path.isfile(cmd))
if os.path.isfile(cmd):
    text = open(cmd, "rb").read()
    s.ok("apex.cmd is CRLF throughout (cmd.exe misreads a label in an LF batch file)",
         b"\r\n" in text and b"\n" not in text.replace(b"\r\n", b""))
    t = text.decode("ascii")
    s.ok("apex.cmd runs the apex script beside it (%~dp0apex) with python, else py -3", "%~dp0apex" in t and "python" in t and "py -3" in t)
    if WINDOWS:
        r = subprocess.run(["cmd", "/d", "/c", cmd, "--help"], capture_output=True, text=True)
        s.eq("apex.cmd --help through cmd.exe: exit code (stderr %r)" % r.stderr[-200:], r.returncode, 0)
        s.ok("apex.cmd --help prints the usage", r.stdout.startswith("usage: apex"), r.stdout[:120])
        r = subprocess.run(["cmd", "/d", "/c", cmd, "nosuch-object"], capture_output=True, text=True)
        s.ok("apex.cmd passes apex's exit code through (an unknown object: not 0)", r.returncode != 0, "rc %d" % r.returncode)
    else:
        print("NOT RUN, NOT ARMED: apex.cmd through cmd.exe: not Windows")

# ---- bin/apex finds a Python by itself ---------------------------------------------------------------------------------
# Seen red on the head `#!/usr/bin/env python3` (sh bin/apex --help with only `python` on PATH):
#   FAIL: bin/apex with python only: exit 127, `/usr/bin/env: 'python3': No such file or directory`
sh = shutil.which("sh")
entry = os.path.join(helpers.ROOT, "bin", "apex")


def run_entry(path_dir, *args):
    return subprocess.run([sh, entry] + list(args), capture_output=True, text=True, env=helpers.clean_env(PATH=path_dir))


if not sh:
    helpers.not_run_case("sh bin/apex", "no sh on PATH")
else:
    def bin_with(name, code):
        d = helpers.mkdtemp("apex-entry-")
        path = helpers.git_tools(d)
        helpers.stub(d, name, code)
        return d, path
    real = "import subprocess, sys\nsys.exit(subprocess.call([%r] + [a for a in sys.argv[1:] if a != '-3']))\n" % sys.executable
    for name in ("python", "py"):
        r = run_entry(bin_with(name, real)[1], "--help")
        s.ok("bin/apex with only `%s` on PATH: exit 0 and the usage (rc %d, stderr %r)" % (name, r.returncode, r.stderr[-200:]),
             r.returncode == 0 and r.stdout.startswith("usage: apex"), r.stdout[:80])
    # control: the Store's `python` is a stub that runs nothing (exit 9009); it is skipped, the next candidate runs
    d, path = bin_with("python3", "import sys\nsys.exit(9009)\n")
    helpers.stub(d, "python", real)
    r = run_entry(path, "--help")
    s.ok("bin/apex skips a python3 that runs nothing (exit 9009) and runs the next candidate (rc %d, stderr %r)" % (r.returncode, r.stderr[-200:]),
         r.returncode == 0 and r.stdout.startswith("usage: apex"), r.stdout[:80])
    r = run_entry(helpers.git_tools(helpers.mkdtemp("apex-entry-")), "--help")
    s.ok("bin/apex with no Python on PATH: non-zero, one line naming python.org/downloads (rc %d, stderr %r)" % (r.returncode, r.stderr),
         r.returncode != 0 and len((r.stdout + r.stderr).strip().splitlines()) == 1
         and "https://www.python.org/downloads/" in r.stdout + r.stderr)
r = subprocess.run([sys.executable, entry, "--help"], capture_output=True, text=True)
s.ok("python bin/apex --help still works: the file stays a Python script", r.returncode == 0 and r.stdout.startswith("usage: apex"), r.stderr[-200:])

# ---- a git.exe lying in the checkout never runs ------------------------------------------------------------------------
# Windows looks a bare name up in the working folder before PATH, unless NoDefaultCurrentDirectoryInExePath is set.
# Seen red before bin/apex set it itself (the same through `sh bin/apex`; apex.cmd already did):
#   FAIL: python bin/apex base: the planted git never ran: got ['-C ...\\planted rev-parse --show-toplevel'], want []
#   FAIL: python bin/apex base: the real git answers, exit code (stderr 'apex base: not a linked worktree: ...'): got 42, want 0
if not WINDOWS:
    helpers.not_run_case("a git.exe planted in the checkout", "only Windows looks a program up in the working folder")
else:
    checkout = helpers.add_worktree(helpers.toy_repo(), "planted")  # `apex base` answers 0 in a linked worktree
    sha = helpers.git(checkout, "rev-parse", "HEAD").strip()
    ran = os.path.join(helpers.mkdtemp("apex-planted-"), "ran")
    helpers.stub(checkout, "git", "import sys\nopen(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')\nsys.exit(1)\n" % ran)
    bare_env = helpers.clean_env()
    bare_env.pop("NODEFAULTCURRENTDIRECTORYINEXEPATH", None)  # os.environ holds its names in capitals on Windows

    def in_checkout(*argv):
        """The run of `argv` in the checkout and what the planted git was asked."""
        r = subprocess.run(argv, cwd=checkout, env=bare_env, capture_output=True, text=True)
        asked = open(ran).read().splitlines() if os.path.exists(ran) else []
        if asked:
            os.remove(ran)
        return r, asked

    s.eq("control: the planted git runs for a bare name without the variable",
         in_checkout(sys.executable, "-c", "import subprocess; subprocess.run(['git', 'planted'])")[1], ["planted"])
    ways = [("python bin/apex", [sys.executable, entry])] + ([("sh bin/apex", [sh, entry])] if sh else [])
    for way, argv in ways:
        r, asked = in_checkout(*argv, "base", sha)
        s.eq("%s base: the planted git never ran" % way, asked, [])
        s.eq("%s base: the real git answers, exit code (stderr %r)" % (way, r.stderr[-200:]), r.returncode, 0)

# ---- the two apex commands that replace them --------------------------------------------------------------------------
repo = os.path.realpath(helpers.toy_repo({"README": "toy\n", "notes.txt": "keep out\n"}))
phase = os.path.join(repo, ".apex", "milestones", "v1", "phases", "01-a")
os.makedirs(os.path.join(phase, "demo"))
for kind, detail in (("stage", "discussing"), ("round", "r1"), ("stage", "planning"), ("stage", "executing go"), ("stage", "reviewing")):
    state.append_audit(phase, kind, detail, sha="abc1234")
helpers.write(phase, "context.md", "# c\n")
helpers.write(phase, "demo/page.html", "<p>x</p>\n")
helpers.write(phase, "run.log", "noise\n")
helpers.write(phase, ".hidden.md", "x\n")
r = helpers.apex(repo, "audit", phase, "--kind", "stage", "--last", "3")
s.eq("apex audit --kind stage --last 3: exit code (stderr %r)" % r.stderr[-200:], r.returncode, 0)
s.eq("apex audit prints the last 3 stage rows, oldest first, as TSV under the header",
     [l.split("\t")[3] for l in r.stdout.splitlines()[1:]], ["planning", "executing go", "reviewing"])
r = helpers.apex(repo, "audit", os.path.join(repo, "nope"))
s.ok("apex audit of a folder with no audit.tsv: exit 1 naming it", r.returncode == 1 and "audit.tsv" in r.stderr, r.stderr[-200:])

helpers.write(repo, "notes.txt", "changed\n")
# A file staged for another commit stays staged and out of this one. Red before `commit --only` (run on 41a752c): the commit also
# held notes.txt, "FAIL: apex docs commit adds the .md and .tsv files and the demo/ pages of .apex/, nothing else".
helpers.git(repo, "add", "notes.txt")
# A walk's run folder (ui-walk/) holds app text written by agents: no Markdown of it is committed. Red before docs_files skipped it:
#   FAIL: apex docs commit adds the .md and .tsv files and the demo/ pages of .apex/, nothing else (the list held .../ui-walk/1-1/findings-T1-breaker.md and 2 more)
for rel in ("findings-T1-breaker.md", "earlier/findings-T1-breaker.md", "T1-breaker-scratch/notes.md", "downloads/export.md"):
    helpers.write(repo, ".apex/milestones/v1/phases/01-a/ui-walk/1-1/" + rel, "app text\n")
WHO = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
       "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "commit.gpgsign", "GIT_CONFIG_VALUE_0": "false"}
r = helpers.apex(repo, "docs", "commit", "-m", "docs: a phase", env=WHO)
s.eq("apex docs commit: exit code (stderr %r)" % r.stderr[-300:], r.returncode, 0)
files = helpers.git(repo, "show", "--name-only", "--format=", "HEAD").split()
s.eq("apex docs commit adds the .md and .tsv files and the demo/ pages of .apex/, nothing else",
     sorted(files), [".apex/milestones/v1/phases/01-a/audit.tsv", ".apex/milestones/v1/phases/01-a/context.md",
                     ".apex/milestones/v1/phases/01-a/demo/page.html"])
s.eq("apex docs commit: the message", helpers.git(repo, "log", "-1", "--format=%s").strip(), "docs: a phase")
s.ok("apex docs commit leaves another changed file uncommitted, and still staged", "M  notes.txt" in helpers.git(repo, "status", "--porcelain"),
     helpers.git(repo, "status", "--porcelain"))
r = helpers.apex(repo, "docs", "commit", "-m", "again", env=WHO)
s.ok("apex docs commit with nothing new: exit 0, says so, no commit", r.returncode == 0 and "nothing" in r.stdout
     and helpers.git(repo, "log", "-1", "--format=%s").strip() == "docs: a phase", r.stdout + r.stderr)

# plasma writes a block into a project's .gitignore that un-ignores the shapes `docs_files` selects; if the two drift, a document is silently not committed. The two lists
# are plasma's contract, copied from COMMITTED and NOT_COMMITTED in its tests/test_framework_ignore_block.py, which holds the block to them: a change here is a change there.
# Seen failing with a wrong shape planted (DOCS without its `ui-walk/` part):
#   FAIL: docs_files returns exactly the shapes plasma un-ignores: got [..., '.apex/milestones/v1/phases/01-x/ui-walk/1-1/demo/page.html', ...]
PH = ".apex/milestones/v1/phases/01-x/"
COMMITTED = [".apex/project.md", ".apex/adr/0001-x.md", ".apex/milestones/v1/milestone.md", ".apex/subprojects/a/project.md",
             ".apex/factory/KEY-1/plan.md", PH + "context.md", PH + "audit.tsv", PH + "research/r.md", PH + "demo/a.html",
             PH + "demo/3/index.html", PH + "demo/settled/page.html"]
NOT_COMMITTED = [".apex/tree.excalidraw", ".apex/progress.spec.json", ".apex/durable/x.key", PH + "research/chart.png",
                 PH + "demo/x.png", PH + "demo/demo-state.json", PH + "demo/run.log",
                 PH + "ui-walk/1-1/findings-T1-breaker.md", PH + "ui-walk/1-1/earlier/notes.md", PH + "ui-walk/1-1/scratch.tsv",
                 PH + "ui-walk/1-1/demo/page.html"]
shapes = helpers.mkdtemp("apex-shapes-")
for rel in COMMITTED + NOT_COMMITTED:
    helpers.write(shapes, rel, "x\n")
s.eq("docs_files returns exactly the shapes plasma un-ignores", state_command.docs_files(shapes), sorted(COMMITTED))

# A phase's board files are documents too: the drawings and pictures under a board/ folder. plasma's block does not un-ignore them, so a
# project's own rule still keeps them local. Seen failing before DOCS took board/:
#   FAIL: docs_files takes the drawings and pictures of a board/ folder, none outside one: got [], want [... 'board/logo/mark.svg', ...]
#   FAIL: a docs commit takes only the board files the folder's .gitignore leaves in: got [], want ['.apex/milestones/v1/phases/01-x/board/pinned.excalidraw']
BOARDS = [PH + "board/mood.excalidraw", PH + "board/logo/mark.svg", PH + "board/refs/a.png", PH + "board/refs/b.jpg"]
NOT_BOARDS = [PH + "board/.hidden.png", PH + "board/notes.py", PH + "board/render.gif", PH + "onboard/x.png", PH + "board.png",
              PH + "ui-walk/1-1/board/shot.png", ".apex/tree.excalidraw",
              PH + "demo/board/shot.png", PH + "demo/3/board/shot.png", PH + "research/board/chart.png"]  # not a phase's board
boards = helpers.mkdtemp("apex-boards-")
for rel in BOARDS + NOT_BOARDS:
    helpers.write(boards, rel, "x\n")
s.eq("docs_files takes the drawings and pictures of a board/ folder, none outside one", state_command.docs_files(boards), sorted(BOARDS))
kept = helpers.toy_repo({"notes.txt": "n\n"})
for name, text in ((".gitignore", "*\n!pinned.excalidraw\n"), ("pinned.excalidraw", "{}\n"), ("other.excalidraw", "{}\n")):
    helpers.write(kept, PH + "board/" + name, text)
r = helpers.apex(kept, "docs", "commit", "-m", "boards", env=WHO)
s.eq("a docs commit takes only the board files the folder's .gitignore leaves in",
     helpers.git(kept, "show", "--name-only", "--format=", "HEAD").split() if r.returncode == 0 and "committed" in r.stdout else [],
     [PH + "board/pinned.excalidraw"])

# ---- several sessions share one checkout: PATH limits the commit, and a refused commit leaves the index as it was -----------
# Red on a682fab, which staged every document and then let the hook refuse:
#   FAIL: a refused docs commit: the index is as it was: got a list holding .apex/other/new.md and .apex/mine/a.md, want the one before
#   FAIL: docs commit .apex/mine: exit code: got 2, want 0 (unrecognized arguments)
shared = helpers.toy_repo({"notes.txt": "n\n", ".apex/mine/old.md": "o\n", ".apex/other/old.md": "o\n", ".apex/other/kept.md": "k\n"})


def docs_commit(*paths, cwd=None):
    return helpers.apex(cwd or shared, "docs", "commit", "-m", "mine", *paths, env=WHO)


def index():
    return helpers.git(shared, "ls-files", "--stage").splitlines()


helpers.write(shared, "notes.txt", "staged by another session\n")
helpers.write(shared, ".apex/other/kept.md", "staged\n")
helpers.git(shared, "add", "notes.txt", ".apex/other/kept.md")
helpers.write(shared, ".apex/other/kept.md", "newer than what is staged\n")
helpers.write(shared, ".apex/other/new.md", "a private name\n")
helpers.write(shared, ".apex/mine/a.md", "a\n")
os.remove(os.path.join(shared, ".apex", "mine", "old.md"))
os.remove(os.path.join(shared, ".apex", "other", "old.md"))
before, tip = index(), helpers.git(shared, "rev-parse", "HEAD")
hook = helpers.write(shared, ".git/hooks/pre-commit", "#!/bin/sh\necho refused by the hook >&2\nexit 1\n", 0o755)
r = docs_commit()
s.ok("a refused docs commit: exit 1 with the hook's line", r.returncode == 1 and "refused by the hook" in r.stderr, r.stdout + r.stderr)
s.eq("a refused docs commit: the index is as it was", index(), before)
s.eq("a refused docs commit: no commit", helpers.git(shared, "rev-parse", "HEAD"), tip)
os.remove(hook)

for bad, why in (("notes.txt", "outside"), (".apex/../notes.txt", "outside"), (".apex/mine/nope", "no document"), (".apex/min", "no document")):
    r = docs_commit(".apex/mine", bad)
    s.ok("docs commit %s: refused by name" % bad, r.returncode == 1 and bad in r.stderr and why in r.stderr, r.stdout + r.stderr)
s.eq("a refused PATH: nothing committed, nothing staged", (helpers.git(shared, "rev-parse", "HEAD"), index()), (tip, before))

r = docs_commit(".apex/mine")
s.eq("docs commit .apex/mine: exit code (stderr %r)" % r.stderr[-300:], r.returncode, 0)
s.eq("docs commit .apex/mine: its document and its deletion, no one else's",
     helpers.git(shared, "show", "--name-status", "--format=", "HEAD").split(), ["A", ".apex/mine/a.md", "D", ".apex/mine/old.md"])
s.eq("docs commit .apex/mine: the other session's files are as they were, staged and not", helpers.git(shared, "status", "--porcelain").splitlines(),
     ["MM .apex/other/kept.md", " D .apex/other/old.md", "M  notes.txt", "?? .apex/other/new.md"])
r = docs_commit("other/new.md", os.path.join(shared, ".apex", "other", "old.md"), cwd=os.path.join(shared, ".apex"))
s.eq("docs commit of a file from inside .apex/ and an absolute deleted one", (r.returncode, helpers.git(shared, "show", "--name-status", "--format=", "HEAD").split()),
     (0, ["A", ".apex/other/new.md", "D", ".apex/other/old.md"]))

toy = helpers.toy_repo({"notes.txt": "n\n", ".apex/w/old.md": "o\n"})


def toy_commit(message):
    return helpers.apex(toy, "docs", "commit", "-m", message, env=WHO)


# A document staged, then renamed or deleted before any commit, is in neither HEAD nor the folder: `commit --only` refuses its path.
# Red on 7f70921: FAIL: docs commit after a staged document is renamed (stderr "git commit failed: error: pathspec '.apex/w/draft.md' did not match any file(s) known to git")
helpers.write(toy, ".apex/w/draft.md", "d\n")
helpers.write(toy, ".apex/w/dropped.md", "x\n")
helpers.git(toy, "add", ".apex/w/draft.md", ".apex/w/dropped.md")
os.rename(os.path.join(toy, ".apex", "w", "draft.md"), os.path.join(toy, ".apex", "w", "final.md"))
os.remove(os.path.join(toy, ".apex", "w", "dropped.md"))
r = toy_commit("docs: final")
s.eq("docs commit after a staged document is renamed (stderr %r)" % r.stderr[-300:],
     (r.returncode, helpers.git(toy, "show", "--name-status", "--format=", "HEAD").split(), helpers.git(toy, "status", "--porcelain").splitlines()),
     (0, ["A", ".apex/w/final.md"], ["AD .apex/w/draft.md", "AD .apex/w/dropped.md"]))
r = toy_commit("again")
s.eq("and then there is nothing to commit", (r.returncode, "nothing to commit" in r.stdout), (0, True))

# What another session staged of a document that is on disk as in HEAD (an edit taken back, a deletion) is no change to commit, and stays staged; a refused
# commit of a document it staged as deleted keeps that too. Red on d775f38: "git commit failed" for the first, and the deletion gone from the index.
for name in ("back.md", "kept.md"):
    helpers.write(toy, ".apex/w/" + name, "1\n")
toy_commit("docs: two")
helpers.write(toy, ".apex/w/back.md", "2\n")
helpers.git(toy, "add", ".apex/w/back.md")
helpers.write(toy, ".apex/w/back.md", "1\n")
helpers.git(toy, "rm", "-q", "--cached", ".apex/w/kept.md")
staged = helpers.git(toy, "diff", "--cached", "--name-status")
for paths in ((), (".apex/w/back.md",), (".apex/w/kept.md",)):
    r = docs_commit(*paths, cwd=toy)
    s.eq("documents as in HEAD, staged otherwise, %r: nothing to commit, the index as it was (stderr %r)" % (paths, r.stderr[-200:]),
         (r.returncode, "nothing to commit" in r.stdout, helpers.git(toy, "diff", "--cached", "--name-status")), (0, True, staged))
helpers.write(toy, ".apex/w/kept.md", "3\n")
hook = helpers.write(toy, ".git/hooks/pre-commit", "#!/bin/sh\nexit 1\n", 0o755)
r = docs_commit(".apex/w/kept.md", cwd=toy)
os.remove(hook)
s.eq("refused, a document staged as deleted: the index as it was", (r.returncode, helpers.git(toy, "diff", "--cached", "--name-status")), (1, staged))
r = toy_commit("docs: kept")
s.eq("then committed as it is on disk, that document alone (stderr %r)" % r.stderr[-200:],
     (r.returncode, helpers.git(toy, "show", "--name-status", "--format=", "HEAD").split()), (0, ["M", ".apex/w/kept.md"]))
helpers.git(toy, "reset", "-q", "--", ".apex/w/back.md")

# A document's name is a name, not a pattern: `[id].html` is also a glob that matches `i.html`. The names go to git as `:(literal)<name>` and not under `--literal-pathspecs`,
# which git hands on to the hooks (GIT_LITERAL_PATHSPECS=1): a pre-commit hook that lists `*.md` would find nothing and pass. Red on a25b9fa:
#   FAIL: docs commit of [id].html: that page alone, the other session's as it was: got (['A', '.apex/w/demo/[id].html', 'A', '.apex/w/demo/i.html'], ''), want (['A', '.apex/w/demo/[id].html'], '?? .apex/w/demo/i.html')
# and with the option in place of the prefix: FAIL: docs commit: a hook's own pattern still matches: got [], want ['.apex/w/demo/i.html']
helpers.write(toy, ".apex/w/demo/[id].html", "mine\n")
helpers.write(toy, ".apex/w/demo/i.html", "another session's\n")
r = docs_commit(".apex/w/demo/[id].html", cwd=toy)
s.eq("docs commit of [id].html: that page alone, the other session's as it was (stderr %r)" % r.stderr[-200:],
     (helpers.git(toy, "show", "--name-status", "--format=", "HEAD").split(), helpers.git(toy, "status", "--porcelain", "--", ".apex/w/demo").strip()),
     (["A", ".apex/w/demo/[id].html"], "?? .apex/w/demo/i.html"))
hook = helpers.write(toy, ".git/hooks/pre-commit", "#!/bin/sh\ngit diff --cached --name-only -- '*.html' > .git/seen\n", 0o755)
r = toy_commit("docs: i")
os.remove(hook)
with open(os.path.join(toy, ".git", "seen"), encoding="utf-8") as f:
    s.eq("docs commit: a hook's own pattern still matches", f.read().split(), [".apex/w/demo/i.html"])

# ---- the shell of a check --------------------------------------------------------------------------------------------
py = sys.executable.replace("\\", "/")
res = verify.run_check('"%s" -c "import sys; print(sys.argv[1])" /c/x' % py, repo)
s.eq("a check's argument /c/x reaches the program as written", res["output"].strip(), "/c/x")
if WINDOWS:
    git_exe = shutil.which("git")
    git_cmd = os.path.dirname(git_exe) if git_exe else None
    for d in [os.path.dirname(git_exe)] if git_exe else []:
        for up in (d, os.path.dirname(d), os.path.dirname(os.path.dirname(d))):
            if os.path.isfile(os.path.join(up, "cmd", "git.exe")):
                git_cmd = os.path.join(up, "cmd")
    old = os.environ["PATH"]
    os.environ["PATH"] = os.pathsep.join([git_cmd, os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")])
    try:
        got = sysutil.posix_shell() if hasattr(sysutil, "posix_shell") else verify._shell()
    finally:
        os.environ["PATH"] = old
    s.ok("with only Git's cmd folder on PATH the check shell is Git's bash", got.lower().endswith("bash.exe")
         and "system32" not in got.lower() and "windowsapps" not in got.lower(), "got %r" % got)
else:
    print("NOT RUN, NOT ARMED: the WSL launcher on PATH: not Windows")

helpers.cleanup()
s.done()
