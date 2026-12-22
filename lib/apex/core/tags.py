"""A repository's tag catalogue and the parcel of a change: its severity and its tags.

The catalogue is `.github/tags.json` as the given ref holds it (`git show <ref>:.github/tags.json`; the working tree is never
read): apex passes the base ref, the review gate `HEAD` of its trusted checkout, so a shallow clone without the base ref still
reads it. A ref without the file gets apex's data/tags.default.json; a malformed file is TagsError naming the field, never the
default. In a `repos` workspace each nested repository is asked for its own catalogue (`load(<its folder>, ref)`).

    {"schema": 1, "unmatched": "medium", "about": "...",
     "tags": {"area:hooks": {"floor": "critical", "paths": ["hooks/**"], "description": "..."}}}

`owner_merges` (optional, a severity, critical when absent) is the severity from which the owner merges; see owner_merges().

A tag's name is its kind and a word (`area:` or `surface:`); its floor is a severity, low < medium < high < critical. A glob is
apex.core.globs's, the one engine (a `{` is refused, since it would be read literally). Every match of a catalogue, of GATE_PATHS and
of `protected_paths` ignores case: a file system or a tool that folds case (`.ENV`, `.Claude/`, `.GITHUB/`) gets no way around a
tag. GATE_PATHS match at any depth.

The parcel (classify): its severity is the highest of each changed path's highest floor (`unmatched` for a path no tag names;
the caller gives both names of a rename, as `changed` does), the floors of the planner's tags, the catalogue tags and `sev:`
labels a person added (in any case of letters), area:protected when a path matches `protected_paths` or DEFAULT_PROTECTED_PATHS (every caller, the gate included, classifies by the one list), area:gate when trusted_edits is non-empty, and
surface:ui for a `ui: true` task. A phase tag (`phase:v2-14`, `phase:to-place`: the milestone, a hyphen and the phase number, or "place it at the next planning") names
the phase a PR (as a label) or an issue belongs to (a plan's phase is its folder: a planner tag is refused); it has no paths and no floor, so a parcel lists it and it never changes the severity.
Nothing lowers it: the gate's own files and apex's recipe (GATE_PATHS) are critical whatever the
catalogue says, and a catalogue cannot set a BUILTIN tag (area:gate, area:hooks, area:secrets, area:protected) below apex's floor. Zero changed paths is an error, never low. Unknown labels are ignored; a planner tag the catalogue lacks is an error.

Imports apex.core.globs and the standard library.
"""
import json
import os
import re
import subprocess

from apex.core import globs

SEVERITIES = ("low", "medium", "high", "critical")
FILE = ".github/tags.json"
DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))),
                       "data", "tags.default.json")
GATE_PATHS = ["**/" + FILE, "**/.github/workflows/**", "**/.github/actions/**", "**/.github/scripts/**", "**/.claude/apex.json"]
# copied-from: marshal-factory lib/merge-decision.ts @999ad209598517a4c826073b5a0edc2a4097a4fa (`DEFAULT_PROTECTED_PATHS` as it stood
# at `ee22770^`, word for word): the globs a task may not write without the security review, in every project.
DEFAULT_PROTECTED_PATHS = ("drizzle/**", "**/migrations/**", "**/auth/**", "**/permissions/**", "**/billing/**", "**/payments/**",
                           ".github/**", "vercel.json", "vercel.ts", "**/.env*")
# Tags apex itself gives, at least at these floors whatever the catalogue says.
BUILTIN = {"area:gate": "critical", "area:hooks": "critical", "area:secrets": "critical", "area:protected": "critical",
           "surface:ui": "medium"}
NAME = re.compile(r"(area|surface):[a-z0-9][a-z0-9-]*\Z")
PHASE = re.compile(r"phase:(to-place|v[0-9]+(\.[0-9]+)?-[0-9]+(\.[0-9]+){0,2})\Z")  # milestone vN or vN.M, phase NN, NN.M or NN.M.K
TOP_KEYS = ("schema", "about", "unmatched", "owner_merges", "tags")
TAG_KEYS = ("floor", "paths", "description")


class TagsError(Exception):
    """A catalogue apex cannot use, a ref it cannot read, or a parcel it cannot compute."""


def is_phase(name):
    """Whether `name` is a phase tag: carried by a parcel, never in a catalogue, never with a floor."""
    return bool(PHASE.match(name))


def rank(severity):
    return SEVERITIES.index(severity)


def validate(data, where):
    """`data` as a catalogue, or TagsError `<where>: <field>: <reason>` for the first problem."""
    def bad(field, reason):
        raise TagsError("%s: %s: %s" % (where, field, reason))
    if not isinstance(data, dict):
        bad("(top)", "not a JSON object")
    for k in data:
        if k not in TOP_KEYS:
            bad(k, "unknown field (known: %s)" % ", ".join(TOP_KEYS))
    if type(data.get("schema")) is not int or data["schema"] != 1:
        bad("schema", "is %r, want 1" % data.get("schema"))
    if data.get("unmatched") not in SEVERITIES:
        bad("unmatched", "is %r, not one of %s" % (data.get("unmatched"), "|".join(SEVERITIES)))
    if "owner_merges" in data and data["owner_merges"] not in SEVERITIES:
        bad("owner_merges", "is %r, not one of %s" % (data["owner_merges"], "|".join(SEVERITIES)))
    if not isinstance(data.get("tags"), dict):
        bad("tags", "not an object of tags")
    for name, t in data["tags"].items():
        field = "tags.%s" % name
        if not NAME.match(name):
            bad(field, "a tag is named area:<word> or surface:<word>")
        if not isinstance(t, dict):
            bad(field, "not an object")
        for k in t:
            if k not in TAG_KEYS:
                bad(field, "unknown field %r (known: %s)" % (k, ", ".join(TAG_KEYS)))
        if t.get("floor") not in SEVERITIES:
            bad(field + ".floor", "is %r, not one of %s" % (t.get("floor"), "|".join(SEVERITIES)))
        paths = t.get("paths")
        if not isinstance(paths, list) or not all(isinstance(g, str) and g for g in paths):
            bad(field + ".paths", "not a list of globs")
        for g in paths:
            if "{" in g:
                bad(field + ".paths", "%r: no braces (apex's globs read `{` literally); write one glob per alternative" % g)
    return data


def owner_merges(catalogue):
    """The severity from which the owner merges: the catalogue's `owner_merges`, critical when it has none."""
    return catalogue.get("owner_merges", "critical")


def default():
    """(apex's default catalogue, "default")."""
    with open(DEFAULT, encoding="utf-8") as f:
        return validate(json.load(f), DEFAULT), "default"


def _git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8")


def read(repo, ref, path):
    """The text of the file `path` as `ref` holds it; None when git says that `ref` has no such file, TagsError when git cannot say."""
    for args in (("ls-tree", "--full-tree", "--name-only", ref, "--", path), ("show", "%s:%s" % (ref, path))):
        r = _git(repo, *args)
        if r.returncode:
            raise TagsError("cannot read %s:%s: %s" % (ref, path, r.stderr.strip()))
        if args[0] == "ls-tree" and not r.stdout:
            return None
    return r.stdout


def load(repo, ref):
    """(catalogue, source) of the repository at `repo` as `ref` holds it: source is `<ref>:.github/tags.json`, or "default"
    when the ref has no such file. TagsError when the ref is no commit there or the file is malformed or cannot be read."""
    if _git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode:
        raise TagsError("%s is not a commit in %s: no catalogue can be read" % (ref, repo))
    spec = "%s:%s" % (ref, FILE)
    text = read(repo, ref, FILE)
    if text is None:
        return default()
    try:
        data = json.loads(text)
    except ValueError as e:
        raise TagsError("%s: (top): not JSON (%s)" % (spec, e))
    return validate(data, spec), spec


def floor(catalogue, tag):
    """The floor of a tag: the catalogue's, raised to apex's own for a BUILTIN tag; None for a tag neither knows."""
    own = (catalogue["tags"].get(tag) or {}).get("floor")
    fixed = BUILTIN.get(tag)
    known = [x for x in (own, fixed) if x]
    return max(known, key=rank) if known else None


def path_tags(path, catalogue):
    """The tags whose globs match `path`, with area:gate for a gate file."""
    out = [name for name, t in catalogue["tags"].items() if globs.matches_any(path, t["paths"], nocase=True)]
    if globs.matches_any(path, GATE_PATHS, nocase=True) and "area:gate" not in out:
        out.append("area:gate")
    return out


def classify(paths, catalogue, tags=(), labels=(), protected=(), trusted=(), ui=False):
    """The parcel {severity, tags, why} of a change touching `paths`; `protected` is the project's own list, DEFAULT_PROTECTED_PATHS always apply."""
    if not paths:
        raise TagsError("no changed path to classify: a parcel is never low by default")
    protected = list(protected) + list(DEFAULT_PROTECTED_PATHS)
    found = set()
    best = [None, None]

    def raise_to(severity, why):
        if best[0] is None or rank(severity) > rank(best[0]):
            best[0], best[1] = severity, why

    for p in paths:
        hit = path_tags(p, catalogue)
        found.update(hit)
        if globs.matches_any(p, protected, nocase=True):
            hit.append("area:protected")
            found.add("area:protected")
        if not hit:
            raise_to(catalogue["unmatched"], "%s matches no tag" % p)
        for t in hit:
            raise_to(floor(catalogue, t), "%s is %s" % (p, t))
    for t in tags:
        f = floor(catalogue, t)
        if f is None:
            raise TagsError("planner tag %s is not in the catalogue" % t)
        found.add(t)
        raise_to(f, "planner tag %s" % t)
    for name in (label.lower() for label in labels):  # as GitHub compares them
        if name.startswith("sev:") and name[4:] in SEVERITIES:
            raise_to(name[4:], "labelled %s" % name)
        elif is_phase(name):
            found.add(name)
        elif floor(catalogue, name):
            found.add(name)
            raise_to(floor(catalogue, name), "labelled %s" % name)
    if trusted:
        found.add("area:gate")
        raise_to(floor(catalogue, "area:gate"), "edits what its checks run")
    if ui:
        found.add("surface:ui")
        raise_to(floor(catalogue, "surface:ui"), "a ui task")
    return {"severity": best[0], "tags": sorted(found), "why": best[1]}


def line(parcel):
    """`<severity> [<tags>]: <why>`."""
    return "%s [%s]: %s" % (parcel["severity"], ", ".join(parcel["tags"]), parcel["why"])


def _entries(repo, base, head):
    """The names of each entry of `base...head`: one, or both of a rename. TagsError when git cannot say."""
    r = _git(repo, "diff", "--name-status", "-M", "-z", "%s...%s" % (base, head))
    if r.returncode:
        raise TagsError("git diff %s...%s failed: %s" % (base, head, r.stderr.strip()))
    fields = r.stdout.split("\0")
    out, i = [], 0
    while i < len(fields) and fields[i]:
        status = fields[i]
        n = 2 if status[0] in "RC" else 1
        out.append(fields[i + 1:i + 1 + n])
        i += 1 + n
    return out


def changed(repo, base, head="HEAD"):
    """The paths `base...head` changes, both names of a rename. TagsError when git cannot say."""
    return list(dict.fromkeys(name for names in _entries(repo, base, head) for name in names))


def edits(repo, paths, base, head="HEAD"):
    """`paths` as core.trusted reads them, each package.json with its patch in `base...head` as GitHub shows it: three lines around a
    change, whatever git's settings say, and none for a file that a rename moved. TagsError when git cannot say."""
    moved = {name for names in _entries(repo, base, head) if len(names) == 2 for name in names}
    out = []
    for path in paths:
        patch = None
        if os.path.basename(path).lower() == "package.json" and path not in moved:
            r = subprocess.run(["git", "-C", repo, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "-U3", "--inter-hunk-context=0",
                                "%s...%s" % (base, head), "--", ":(top,literal)" + path], capture_output=True)
            if r.returncode:
                raise TagsError("git diff %s...%s failed: %s" % (base, head, r.stderr.decode("utf-8", "replace").strip()))
            _, hunk, rest = r.stdout.decode("utf-8", "replace").partition("\n@@ ")  # bytes: a carriage return ends no line of a patch
            patch = "@@ " + rest if hunk else None
        out.append({"path": path, "patch": patch})
    return out
