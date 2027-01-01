# copied-from: marshal-factory lib/globs.ts @999ad209598517a4c826073b5a0edc2a4097a4fa, ported to Python.
"""Path globs: `**` spans directories, `*` and `?` stay inside one, and a leading `**/` also matches the root.

`vercel.json` names the root file only, `*.ts` a `.ts` file of the root, `**/migrations/**` a `migrations` directory at
any depth, root included. A glob must cover the whole path (`dir/**` also the name `dir`, see matches). Everything else, `[`, `{` and `+` among it, is literal. With
`nocase` a glob ignores case (`**/.env` matches `.ENV`), for names a file system or a tool may spell either way.
"""
import functools
import re


# Unbounded: the globs come from configuration, and a bound under their number would rebuild every one for every path.
@functools.lru_cache(maxsize=None)
def glob_to_regex(glob, nocase=False):
    """The compiled pattern of a glob."""
    source = []
    i = 0
    while i < len(glob):
        c = glob[i]
        if c == "*" and glob[i + 1:i + 2] == "*":
            if glob[i + 2:i + 3] == "/":
                source.append("(?:.*/)?")
                i += 3
            else:
                source.append(".*")
                i += 2
        elif c == "*":
            source.append("[^/]*")
            i += 1
        elif c == "?":
            source.append("[^/]")
            i += 1
        else:
            source.append(re.escape(c))
            i += 1
    return re.compile("".join(source) + r"\Z", re.DOTALL | (re.IGNORECASE if nocase else 0))


def glob_problem(glob):
    """Why a configured glob is refused, or None: it has to name a path as git lists one, and `{` is literal here."""
    if glob == glob.strip() and not set("{\\") & set(glob) and {"", ".", ".."}.isdisjoint(glob.split("/")):
        return None
    return ("%r names no path (an outer space, `{`, `\\`, or an empty, `.` or `..` part): write one from the repository's root, "
            "`dir/**` for a folder, one per alternative, `?` for a brace in a name" % glob)


def matches(path, glob, nocase=False, folder=True):
    """True when the glob covers the whole path, or, with `folder`, the glob is `dir/**` and the path is that folder's own name (a
    submodule or a link, which git and GitHub list by that name alone)."""
    rx = glob_to_regex(glob, nocase)
    return rx.match(path) is not None or folder and glob.endswith("/**") and rx.match(path + "/") is not None


def matches_any(path, globs, nocase=False, folder=True):
    """True when any of the globs covers the path (see matches); False for no globs."""
    return any(matches(path, g, nocase, folder) for g in globs)
