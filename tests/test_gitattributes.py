#!/usr/bin/env python3
"""A checkout on Windows gets the same bytes as one on Linux or macOS.

Git for Windows ships `core.autocrlf=true`, which turns every LF of a text file into CRLF at checkout unless
.gitattributes says otherwise: the phase templates then lose their `---` frontmatter lines in a Windows run of
tests/test_state.py. Every tracked text file must check out LF with autocrlf on, except a `.cmd` file, which
cmd.exe reads best as CRLF (tests/test_entry.py wants bin/apex.cmd CRLF throughout, on every system).

The files are checked out with `git checkout-index --prefix` into a temp dir, under `-c core.autocrlf=true`
(a one-command override: nothing of the repository's or the machine's config is touched). A blob that already holds
a CR is the file's own content and is left out; a blob with a NUL byte is binary. A symbolic link is checked out as
a small text file holding its target where links are off, so the repository tracks none.

adapted-from: plasma tests/test_gitattributes.py (the same check, on helpers.Suite, with a toy repo as negative control)

Seen red on the tree without .gitattributes:
  FAIL: text files that check out with the wrong line ending under core.autocrlf=true (LF, CRLF for .cmd): got ['.github/ISSUE_TEMPLATE/...', ...], want []
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

s = helpers.Suite()


def git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, env=helpers.clean_env(), check=True).stdout


def checkout_endings(root):
    """(the text files looked at, the ones whose checkout under core.autocrlf=true has the wrong line ending, the symbolic links)."""
    entries = [l.split(b"\t", 1) for l in git(root, "ls-files", "-s", "-z").split(b"\0") if l]
    modes = {path.decode(): meta.split()[0].decode() for meta, path in entries}
    tmp = helpers.mkdtemp("apex-eol-")
    prefix = tmp.replace(os.sep, "/") + "/"
    git(root, "-c", "core.autocrlf=true", "-c", "core.symlinks=false", "checkout-index", "-a", "-f", "--prefix=" + prefix)
    looked, wrong = [], []
    for path, mode in modes.items():
        if mode not in ("100644", "100755"):
            continue
        blob = git(root, "cat-file", "blob", ":" + path)
        if b"\0" in blob or b"\r" in blob or b"\n" not in blob:
            continue
        with open(os.path.join(tmp, *path.split("/")), "rb") as fh:
            out = fh.read()
        looked.append(path)
        if (b"\r\n" in out) != path.endswith(".cmd"):
            wrong.append(path)
    return looked, sorted(wrong), sorted(p for p, m in modes.items() if m == "120000")


looked, wrong, links = checkout_endings(helpers.ROOT)
s.eq("tracked symbolic links", links, [])
s.eq("text files that check out with the wrong line ending under core.autocrlf=true (LF, CRLF for .cmd)", wrong, [])
s.ok("text files looked at > 50", len(looked) > 50, "%d" % len(looked))

# negative controls: a toy repo without .gitattributes gets CRLF in its .md (a .cmd gets CRLF anyway); with only the first rule
# the .cmd is LF; with the repository's own file both are right
files = {"a.md": "x\ny\n", "run.cmd": "x\ny\n"}
looked_t, wrong_t, _ = checkout_endings(helpers.toy_repo(files))
s.eq("negative control: no .gitattributes, the .md is wrong", wrong_t, ["a.md"])
_, wrong_t, _ = checkout_endings(helpers.toy_repo(dict(files, **{".gitattributes": "* text=auto eol=lf\n"})))
s.eq("negative control: without the *.cmd rule, the .cmd is wrong", wrong_t, ["run.cmd"])
attrs_path = os.path.join(helpers.ROOT, ".gitattributes")
if s.ok(".gitattributes exists", os.path.isfile(attrs_path)):
    with open(attrs_path, encoding="utf-8", newline="") as f:
        attrs = f.read()
    looked_t, wrong_t, _ = checkout_endings(helpers.toy_repo(dict(files, **{".gitattributes": attrs})))
    s.eq("the repository's .gitattributes puts both right", wrong_t, [])
    s.ok("the toy repo's files were looked at", len(looked_t) == 3, repr(looked_t))
s.done()
