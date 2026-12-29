#!/usr/bin/env python3
"""The commit status `Review gate` of a PR: who reviews and who merges follows from the tags of what the PR changes.

Parcel: apex.core.tags classifies the PR's changed paths (both names of a rename, from GitHub's file listing) by the catalogue
`.github/tags.json` as HEAD of this checkout holds it, with the PR's labels (a `sev:` label or a catalogue tag only raise) and
apex.core.trusted's edits to what the checks run and the project's `protected_paths` (both of the recipe `.claude/apex.json` at HEAD,
when one is committed). The rules,
this script and the catalogue are all the default branch's: .github/workflows/review-gate.yml (beside this folder, at the root of apex's
repository, which is also the root of this script's checkout: apex's package is in lib/) runs on pull_request_target and
issue_comment, checks out the base or default branch and never the PR, and reads the PR through the API alone.

A status keys on (repo, sha, context), not on the PR, so the gate decides a head commit: from every open PR into the
repository's default branch at that head (a duplicate PR, a fork's), with their labels and changed files united and their
records ordered by created_at, the newest at the head deciding (evaluate_head). The PR that triggered the run must itself be
open into the default branch at that head, when the run starts and again right before the post; otherwise nothing is posted
(a stacked, closed, retargeted or force-pushed PR: its own event decides).

Called from another repository (GATE_REPO names its checkout), the catalogue and the recipe are that repository's, read at its
HEAD, while the rules and this script are always the checkout this file is in (the gate provider's, pinned by the caller).

Decision: low passes at once. Medium and high pass when the newest collaborator review record at the head passes
apex.core.record (judge). A PR at or above the catalogue's `owner_merges` (critical when it has none), or labelled `review`, never
passes here: pending, "owner merges", and the owner's merge is what releases it. A bot's PR follows the same rules; a record whose
author is `dependabot` counts only when GitHub shows that Dependabot opened every PR at the head and wrote every commit of them
(core.record.not_dependabots), which is asked for such a record alone. The status reads `<severity> [<tags>]: <what passed or is owed>`.

Run with GH_TOKEN, REPO and PR in the environment. Once the first read shows an open PR into the default branch, any failure (a
failed call, a failed import of the rules, an unreadable catalogue or recipe, a file listing that falls short) posts `error` on its
head, so a status left by an earlier run cannot stand. When the first read fails there is no head to post on.
"""
import json
import os
import subprocess
import sys

CONTEXT = "Review gate"
OWNER_LABEL = "review"
ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
RECIPE = ".claude/apex.json"
# Characters of `what` kept before a tag is dropped, as many as `review record valid at <sha>`: apex pr and the sidebar read that text.
KEPT_WHAT = 30


def rules():
    """apex's tags, record and trusted modules, imported from this checkout (the base side): an ImportError when it has none. The
    folder is appended, so a module put beside apex's package can never stand in for one of the standard library."""
    sys.path.append(os.path.join(ROOT, "lib"))
    from apex.core import record, tags, trusted
    return tags, record, trusted


def recipe(root, tags):
    """(checks, protected_paths) of the recipe committed at HEAD of `root`: the checks as written, None when it has none; the globs, []
    when it has none. No recipe is (None, []); `tags` reads it."""
    text = tags.read(root, "HEAD", RECIPE)
    if text is None:
        return None, []
    project = json.loads(text).get("project")
    if project is not None and not isinstance(project, dict):
        raise ValueError("project is %r, not a table" % (project,))
    project = project or {}
    protected = project.get("protected_paths")
    if protected is not None and not (isinstance(protected, list) and all(isinstance(x, str) for x in protected)):
        raise ValueError("project.protected_paths is %r, not a list of globs" % (protected,))
    return project.get("checks"), protected or []


def describe(severity, tags, what, tail=""):
    """`<severity> [<tags>]: <what><tail>` in GitHub's 140 characters, `tail` whole: `what` is cut first; to leave it KEPT_WHAT of them,
    tags are dropped from the end, `...` standing for them."""
    head_part, kept = "%s [%s]: " % (severity, ", ".join(tags)), len(tags)
    while kept and len(head_part) + min(len(what), KEPT_WHAT) + len(tail) > 140:
        kept -= 1
        head_part = "%s [%s]: " % (severity, ", ".join(tags[:kept] + ["..."]))
    room = 140 - len(head_part) - len(tail)
    if len(what) > room:
        what = what[:room - 3] + "..."
    return head_part + what + tail


def decide(parcel, labels, head, files, comments, record, reaches, metas, commits):
    """(state, description) of the status for a classified parcel; `reaches` says its severity is at or above the catalogue's
    `owner_merges`; `commits(meta)` lists the commits of one of the pulls `metas`."""
    sev = parcel["severity"]
    owner = reaches or OWNER_LABEL in [x.lower() for x in labels]
    tail = "; owner merges" if owner else ""
    if sev == "low":
        return ("pending" if owner else "success"), describe(sev, parcel["tags"], "CI alone", tail)
    rec, owed = record.judge(comments, sev, head, files)
    if owed == record.NOT_DEPENDABOT:
        why = next((w for m in metas if (w := record.not_dependabots(m, commits(m)))), None)
        rec, owed = (None, why) if why else record.judge(comments, sev, head, files, dependabot=True)
    what = "review record valid at %s" % head[:7] if rec else owed
    if owner:
        return "pending", describe(sev, parcel["tags"], what, tail)
    return ("success" if rec else "pending"), describe(sev, parcel["tags"], what)


def evaluate(meta, files, comments, catalogue_root=None):
    """(state, description) of a PR: `meta` GitHub's pull, `files` its file listing, `comments` its issue comments."""
    return evaluate_head([(meta, files, comments)], catalogue_root)


def evaluate_head(prs, catalogue_root=None, commits=lambda meta: []):
    """(state, description) of one head commit from every open PR into the default branch at it, [(meta, files, comments)]: a
    status keys on the commit, not the PR, so their labels are united (a label only raises), their changed files too (the most
    restrictive class wins), and their collaborator records ordered by created_at (the newest at the head decides).
    `commits(meta)` lists a PR's commits; without it no change is Dependabot's."""
    tags, record, trusted = rules()
    catalogue_root = catalogue_root or os.environ.get("GATE_REPO") or ROOT
    for meta, files, _ in prs:
        # A type change (a symlink made a regular file) is listed twice, removed and added, and counted once in changed_files:
        # compare distinct names. A short listing still refuses.
        names = len({f["filename"] for f in files})
        if names != meta["changed_files"]:
            raise RuntimeError("listed %d of %d changed files" % (names, meta["changed_files"]))
    head = prs[0][0]["head"]["sha"]
    listed = [f for _, fs, _ in prs for f in fs]
    files = list(dict.fromkeys(f["filename"] for f in listed))
    labels = list(dict.fromkeys(x["name"] for m, _, _ in prs for x in m.get("labels") or []))
    comments = sorted((c for _, _, cs in prs for c in cs), key=lambda c: c.get("created_at") or "")
    paths = list(dict.fromkeys(files + [f["previous_filename"] for f in listed if f.get("previous_filename")]))
    catalogue, source = tags.load(catalogue_root, "HEAD")
    checks, protected = recipe(catalogue_root, tags)
    if checks in (None, []):
        print("checks: NOT RUN, NOT ARMED (no checks in a committed %s)" % RECIPE)
    parcel = tags.classify(paths, catalogue, labels=labels, protected=protected, trusted=trusted.trusted_edits(paths, checks))
    print("catalogue %s: %s" % (source, tags.line(parcel)))
    reaches = tags.rank(parcel["severity"]) >= tags.rank(tags.owner_merges(catalogue))
    return decide(parcel, labels, head, files, comments, record, reaches, [m for m, _, _ in prs], commits)


def gh(args):
    r = subprocess.run(["gh", "api"] + args, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("gh api %s: exit %d: %s" % (" ".join(args), r.returncode, r.stderr.strip()))
    return r.stdout


def run(repo, pr, api=gh):
    meta = json.loads(api(["repos/%s/pulls/%s" % (repo, pr)]))
    head = meta["head"]["sha"]
    default = meta["base"]["repo"]["default_branch"]

    def still(m):
        return m.get("state") == "open" and (m.get("base") or {}).get("ref") == default and m["head"]["sha"] == head

    if not still(meta):
        # A status keys on (repo, sha, context): one posted for a PR into another branch, or a closed one, would stand for any
        # PR into the default branch that shares this head.
        print("%s: PR %s is %s into %s, not an open PR into %s: nothing posted" % (CONTEXT, pr, meta.get("state"),
                                                                                  (meta.get("base") or {}).get("ref"), default))
        return 0

    def lines(path):
        # One object a line. Not splitlines(): JSON leaves other line separators as they are inside a string.
        return [json.loads(x) for x in api(["--paginate", path, "--jq", ".[]"]).split("\n") if x]

    def post(state, desc):
        api(["-X", "POST", "repos/%s/statuses/%s" % (repo, head), "-f", "state=" + state, "-f", "context=" + CONTEXT,
             "-f", "description=" + desc[:140]])

    try:
        # Every open PR into the default branch at this head (a duplicate, a fork's): the status is the commit's, so all of them
        # decide it together. The listing lacks changed_files, so each is read in full.
        open_prs = lines("repos/%s/pulls?state=open&base=%s&per_page=100" % (repo, default))
        group = [m for m in open_prs if m["head"]["sha"] == head and str(m["number"]) != str(pr)]
        metas = [meta] + [x for x in (json.loads(api(["repos/%s/pulls/%s" % (repo, m["number"])])) for m in group) if still(x)]
        prs = [(m, lines("repos/%s/pulls/%s/files" % (repo, m["number"])), lines("repos/%s/issues/%s/comments" % (repo, m["number"])))
               for m in metas]
        state, desc = evaluate_head(prs, commits=lambda m: lines("repos/%s/pulls/%s/commits" % (repo, m["number"])))
        now = json.loads(api(["repos/%s/pulls/%s" % (repo, pr)]))
        if not still(now):
            print("%s: PR %s changed while deciding (now %s into %s at %s): nothing posted (its own event decides)" % (
                CONTEXT, pr, now.get("state"), (now.get("base") or {}).get("ref"), now["head"]["sha"][:7]))
            return 0
        post(state, desc)
        print("%s on %s (PRs %s): %s, %s" % (CONTEXT, head[:7], ", ".join(str(m["number"]) for m in metas), state, desc))
    except Exception as e:
        post("error", "the gate could not decide: %s" % e)
        raise
    return 0


if __name__ == "__main__":
    sys.exit(run(os.environ["REPO"], os.environ["PR"]))
