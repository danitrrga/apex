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
import threading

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

# ---- the index of the checkout is locked from before the commit until it holds what was committed ------------------------------
# Red on 7f70921, which committed on a copy of the index and then ran `git reset` on the real one:
#   FAIL: another commit between the docs commit and the index: it takes the documents back out: got ['D', '.apex/w/a.md'], want []
#   FAIL: docs commit under another git's index.lock: no commit: got '21e56fa...', want '59b8b09...'
# and with INDEX_WAIT_S = 0: FAIL: docs commit waits for an index.lock that goes away: got (1, 'docs: a'), want (0, 'docs: b')
locked = helpers.toy_repo({"notes.txt": "n\n", ".apex/w/old.md": "o\n"})
lock = os.path.join(locked, ".git", "index.lock")


def locked_commit(message):
    return helpers.apex(locked, "docs", "commit", "-m", message, env=WHO)


helpers.write(locked, ".apex/w/a.md", "a\n")
hook = helpers.write(locked, ".git/hooks/post-commit", "#!/bin/sh\nunset GIT_INDEX_FILE GIT_DIR GIT_PREFIX\n[ -e .git/fired ] && exit 0\n: > .git/fired\n"
                     "git commit -q --allow-empty -m between\nexit 0\n", 0o755)
r = locked_commit("docs: a")
s.ok("the post-commit hook fired", os.path.exists(os.path.join(locked, ".git", "fired")))
s.eq("another commit between the docs commit and the index: it takes the documents back out",
     [w for w in helpers.git(locked, "log", "--name-status", "--format=", "--diff-filter=D").split()], [])
s.eq("docs commit with that hook: done, the index as in HEAD, no lock left",
     (r.returncode, helpers.git(locked, "diff", "--cached", "--name-only"), os.path.exists(lock)), (0, "", False))
os.remove(hook)

helpers.write(locked, ".apex/w/b.md", "b\n")
helpers.write(locked, ".git/index.lock", "")
tip = helpers.git(locked, "rev-parse", "HEAD")
r = locked_commit("docs: b")
s.eq("docs commit under another git's index.lock: no commit", helpers.git(locked, "rev-parse", "HEAD"), tip)
s.ok("docs commit under another git's index.lock: exit 1, the line names it, and it is still there",
     r.returncode == 1 and "index.lock" in r.stderr and os.path.exists(lock), r.stdout + r.stderr)
release = threading.Timer(2, os.remove, [lock])  # the other git ends while this one waits
release.start()
r = locked_commit("docs: b")
release.join()
s.eq("docs commit waits for an index.lock that goes away", (r.returncode, helpers.git(locked, "log", "-1", "--format=%s").strip()), (0, "docs: b"))

# an index left behind HEAD (a kill, then the lock deleted by hand): the next docs commit repairs it, as the message says
with open(os.path.join(locked, ".git", "index"), "rb") as f:
    behind = f.read()
helpers.write(locked, ".apex/w/c.md", "c\n")
locked_commit("docs: c")
with open(os.path.join(locked, ".git", "index"), "wb") as f:
    f.write(behind)
s.ok("the index is behind HEAD", "c.md" in helpers.git(locked, "diff", "--cached", "--name-only"))
r = locked_commit("again")
s.eq("docs commit repairs an index behind HEAD", (r.returncode, helpers.git(locked, "diff", "--cached", "--name-only")), (0, ""))

# A document staged, then renamed or deleted before any commit, is in neither HEAD nor the index that `git add` leaves: `commit --only` refuses its path.
# Red on 7f70921: FAIL: docs commit after a staged document is renamed (stderr "git commit failed: error: pathspec '.apex/w/draft.md' did not match any file(s) known to git")
helpers.write(locked, ".apex/w/draft.md", "d\n")
helpers.write(locked, ".apex/w/dropped.md", "x\n")
helpers.git(locked, "add", ".apex/w/draft.md", ".apex/w/dropped.md")
os.rename(os.path.join(locked, ".apex", "w", "draft.md"), os.path.join(locked, ".apex", "w", "final.md"))
os.remove(os.path.join(locked, ".apex", "w", "dropped.md"))
r = locked_commit("docs: final")
s.eq("docs commit after a staged document is renamed (stderr %r)" % r.stderr[-300:],
     (r.returncode, helpers.git(locked, "show", "--name-status", "--format=", "HEAD").split(), helpers.git(locked, "status", "--porcelain")),
     (0, ["A", ".apex/w/final.md"], ""))

# The commit is made and the call that made it still ends badly: git exits non-zero after HEAD moved (a hook that takes away the lock git is about to rename: "repository has
# been updated, but unable to write new index file"), or Ctrl-C comes in a slow post-commit hook. The interrupt is planted in this process, after the real commit: a real Ctrl-C
# reaches a console's whole process group, which a test on Windows cannot do reliably; both ends share the code from there on.
# Red on a25b9fa, where the lock went and the index lacked the document:
#   FAIL: git commit ends non-zero after HEAD moved: the index holds the document, no lock left: got ('.apex/w/late.md\\n', False), want ('', False)
#   FAIL: docs commit interrupted after HEAD moved: the index holds the document, no lock left: got ('.apex/w/cut.md\\n', False), want ('', False)
def after():
    return helpers.git(locked, "diff", "--cached", "--name-only"), os.path.exists(lock)


helpers.write(locked, ".apex/w/late.md", "l\n")
hook = helpers.write(locked, ".git/hooks/reference-transaction", "#!/bin/sh\n[ \"$1\" = committed ] && [ -n \"$GIT_INDEX_FILE\" ] && rm -f \"$GIT_INDEX_FILE.lock\"\nexit 0\n", 0o755)
r = locked_commit("docs: late")
os.remove(hook)
s.eq("git commit ends non-zero after HEAD moved: the commit is there", helpers.git(locked, "log", "-1", "--format=%s").strip(), "docs: late")
s.eq("git commit ends non-zero after HEAD moved: the index holds the document, no lock left", after(), ("", False))
s.ok("git commit ends non-zero after HEAD moved: exit 1 with git's own error", r.returncode == 1 and "unable to write new index file" in r.stderr and not r.stdout, r.stdout + r.stderr)
r = locked_commit("again")
s.ok("git commit ends non-zero after HEAD moved: a second run finds nothing to commit", r.returncode == 0 and "nothing to commit" in r.stdout, r.stdout + r.stderr)

# HEAD moved by another session's commit while ours is refused, by the hook or by git ("cannot lock ref 'HEAD'"): a moved HEAD does not say that our commit was made.
# Red on f7e546b, for both: FAIL: another commit lands while the hook refuses ours: exit 1, the error shown, nothing claimed: committed <the other commit's sha>
helpers.write(locked, "notes.txt", "staged by another session\n")
helpers.git(locked, "add", "notes.txt")
for who_refuses, code, said in (("the hook", 1, "refused by the hook"), ("git", 0, "cannot lock ref")):
    label = "another commit lands while %s refuses ours" % who_refuses
    helpers.write(locked, ".apex/w/held.md", "h\n")
    hook = helpers.write(locked, ".git/hooks/pre-commit", "#!/bin/sh\ngit update-ref HEAD \"$(git commit-tree 'HEAD^{tree}' -p HEAD -m other)\"\necho refused by the hook >&2\nexit %d\n" % code, 0o755)
    r = locked_commit("docs: held")
    os.remove(hook)
    s.eq("%s: HEAD is the other commit" % label, helpers.git(locked, "log", "-1", "--format=%s").strip(), "other")
    s.ok("%s: exit 1, the error shown, nothing claimed" % label, r.returncode == 1 and said in r.stderr and not r.stdout, r.stdout + r.stderr)
    s.eq("%s: the document is in neither HEAD nor the index, the other session's file still staged, no lock left" % label,
         (helpers.git(locked, "ls-tree", "-r", "--name-only", "HEAD", "--", ".apex/w/held.md"), after()), ("", ("notes.txt\n", False)))
os.remove(os.path.join(locked, ".apex", "w", "held.md"))
helpers.git(locked, "reset", "-q", "--hard")


def cut(moved):
    """`_commit` of a new document interrupted at its `git commit`, after the real call when `moved`, else before it: whether the interrupt came through."""
    real, name = subprocess.run, ".apex/w/cut.md" if moved else ".apex/w/early.md"

    def run(argv, *args, **kw):
        if "commit" not in argv:
            return real(argv, *args, **kw)
        if moved:
            real(argv, *args, **kw)
        raise KeyboardInterrupt
    helpers.write(locked, name, "c\n")
    keep = dict(os.environ)
    os.environ.update(WHO)
    subprocess.run = run
    try:
        state_command._commit(locked, [name], "docs: cut")
    except KeyboardInterrupt:
        return True
    finally:
        subprocess.run = real
        os.environ.clear()
        os.environ.update(keep)
    return False


tip = helpers.git(locked, "rev-parse", "HEAD")
s.eq("docs commit interrupted before HEAD moved: still an interrupt, nothing committed or staged, no lock left", (cut(False), helpers.git(locked, "rev-parse", "HEAD"), after()), (True, tip, ("", False)))
s.eq("docs commit interrupted after HEAD moved: still an interrupt, the commit is there", (cut(True), helpers.git(locked, "log", "-1", "--format=%s").strip()), (True, "docs: cut"))
s.eq("docs commit interrupted after HEAD moved: the index holds the document, no lock left", after(), ("", False))

# A document's name is a name, not a pattern: `[id].html` is also a glob that matches `i.html`. The names go to git as `:(literal)<name>` and not under `--literal-pathspecs`,
# which git hands on to the hooks (GIT_LITERAL_PATHSPECS=1): a pre-commit hook that lists `*.md` would find nothing and pass. Red on a25b9fa:
#   FAIL: docs commit of [id].html: that page alone, the other session's as it was: got (['A', '.apex/w/demo/[id].html', 'A', '.apex/w/demo/i.html'], ''), want (['A', '.apex/w/demo/[id].html'], '?? .apex/w/demo/i.html')
# and with the option in place of the prefix: FAIL: docs commit: a hook's own pattern still matches: got [], want ['.apex/w/demo/i.html']
helpers.write(locked, ".apex/w/demo/[id].html", "mine\n")
helpers.write(locked, ".apex/w/demo/i.html", "another session's\n")
r = docs_commit(".apex/w/demo/[id].html", cwd=locked)
s.eq("docs commit of [id].html: that page alone, the other session's as it was (stderr %r)" % r.stderr[-200:],
     (helpers.git(locked, "show", "--name-status", "--format=", "HEAD").split(), helpers.git(locked, "status", "--porcelain", "--", ".apex/w/demo").strip()),
     (["A", ".apex/w/demo/[id].html"], "?? .apex/w/demo/i.html"))
hook = helpers.write(locked, ".git/hooks/pre-commit", "#!/bin/sh\ngit diff --cached --name-only -- '*.html' > .git/seen\n", 0o755)
r = locked_commit("docs: i")
os.remove(hook)
with open(os.path.join(locked, ".git", "seen"), encoding="utf-8") as f:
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
