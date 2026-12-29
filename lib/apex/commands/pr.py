"""`apex pr`: a pull request read in one call, and waited on in one background call.

    apex pr status N
    apex pr wait N [--timeout S]

Both read the PR with GraphQL through core.gh (so a transient failure of the read is retried), for the repository of the checkout's
`origin`; the check runs and status contexts come page after page by their cursor. `status` writes nothing to GitHub: it prints one line and
exits 0:

    PR #7 open; checks 2/3; Review gate pending: <text>; auto-merge on; head <sha>

(state: open, draft, merged or closed; checks passed of those that count, but the gate; the gate's state and text, `none` when it has not
been posted; auto-merge on when GitHub holds a request). A check counts when the base branch requires it: the names its rulesets and its
classic protection require (read from GitHub: the branch's `protection`, which needs read access only), and a name is met only by a context
GitHub says is the required one (`isRequired` on a check run or status context, `Review gate` included). A required name that has not reported
is not in the PR's list of checks: it is pending, never green. When no check is required, when the required names cannot be read, or when the
PR is held to a name that list lacks, every check counts (and every name either gives still has to report). A check run of an older run of a
workflow and event counts only when the newest run has its name too (`_newest`), and a name is read once per workflow (or app) and event,
from the run of it that started last.
`wait` reads again every `APEX_PR_POLL_S` (30 s) and, on the first read that decides (or at the timeout), writes the PR's status comment (below),
prints that line with ` -> <outcome>` and exits:

    0    merged
    1    a failed check run or status, a Review gate failure or error, a conflict with the base (mergeStateStatus DIRTY), closed unmerged
    3    the owner's move: the gate's text says owner merges, a `review` label, or every check and the gate green with no auto-merge request
    124  still pending at --timeout (default 1500 s, so it ends before Claude Code's 30-minute background limit): run it again
    2    a usage error, a PR the read does not find, an origin that is not GitHub, or a gh that failed after its tries
    77   no gh or no login: NOT RUN, NOT ARMED

A check that is not seen yet (no check run, no gate status, a required name that has not reported, a page of contexts that could not be read,
or a push while the pages were read twice: that read decides nothing and writes no comment) is pending, never green.

The status comment is the first collaborator's comment of the PR that starts with `<!-- apex:pr-status -->` (a comment that only quotes it is
left alone), created or edited in place in the repository the read used (core.gh.upsert_comment; an unchanged one is not written again): what to do (the
owner merges, auto-merge is armed, a required check is failing, waiting), the severity and tags the `Review gate` status gives, what is still
owed, and each check with whether it is required and its state. A comment that cannot be written is a line on stderr; it never changes the exit code.
"""
import os
import re
import sys
import time
import urllib.parse

from apex import util
from apex.core import gh

USAGE = "usage: apex pr status N\n       apex pr wait N [--timeout S]\n"
TIMEOUT_S = 1500.0
POLL_S = 30.0
GATE = "Review gate"
QUERY = """query($owner: String!, $name: String!, $number: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number state isDraft mergedAt headRefOid mergeStateStatus baseRefName
      autoMergeRequest { enabledAt }
      labels(first: 50) { nodes { name } }
      commits(last: 1) { nodes { commit { statusCheckRollup { contexts(first: 100, after: $after) {
        totalCount pageInfo { hasNextPage endCursor } nodes {
        __typename
        ... on CheckRun { name status conclusion startedAt completedAt isRequired(pullRequestNumber: $number)
          checkSuite { app { slug } workflowRun { databaseId event workflow { databaseId name } } } }
        ... on StatusContext { context state description createdAt isRequired(pullRequestNumber: $number) }
      } } } } } }
    }
  }
}
"""
PASSED_RUN = {"SUCCESS", "NEUTRAL", "SKIPPED"}
PENDING_STATUS = {"PENDING", "EXPECTED"}
MARKER = "<!-- apex:pr-status -->"
MAX_PAGES = 10  # of 100 contexts: past that the rest is not seen, so the PR is pending, never green
PASSED_WHAT = ("CI alone", "review record valid at")  # what gate/review_gate.py says when nothing is owed (then ` <sha>`)
GATE_TEXT = re.compile(r"(?P<severity>\S+) \[(?P<tags>[^\]]*)\]: ?(?P<what>.*)")


class Usage(Exception):
    pass


class NotFound(Exception):
    pass


def _parse(argv):
    if len(argv) < 2 or argv[0] not in ("status", "wait"):
        raise Usage("a verb (status or wait) and a PR number")
    verb, n, rest = argv[0], argv[1], list(argv[2:])
    if not re.fullmatch(r"[1-9][0-9]*", n):
        raise Usage("N is a PR number, got %r" % n)
    timeout = TIMEOUT_S
    if verb == "wait" and rest[:1] == ["--timeout"] and len(rest) == 2:
        try:
            timeout = float(rest[1])
        except ValueError:
            timeout = -1
        if not timeout >= 0:
            raise Usage("--timeout is a number of seconds, got %r" % rest[1])
        rest = []
    if rest:
        raise Usage("unexpected %s" % " ".join(rest))
    return verb, int(n), timeout


def _get(where, number, after=None):
    """The `pullRequest` object of one read, its contexts starting after the cursor `after`. NotFound when GitHub has no such PR."""
    variables = {"owner": where[0], "name": where[1], "number": number}
    if after:
        variables["after"] = after
    try:
        got = gh.api("graphql", "POST", {"query": QUERY, "variables": variables})
    except gh.GhNotArmed:
        raise
    except gh.GhError as e:
        if "Could not resolve to a PullRequest" in str(e):
            raise NotFound(number)
        raise
    pr = (((got or {}).get("data") or {}).get("repository") or {}).get("pullRequest")
    if not isinstance(pr, dict):
        raise NotFound(number)
    return pr


def _contexts(pr):
    commit = ((pr.get("commits") or {}).get("nodes") or [{}])[0].get("commit") or {}
    return ((commit.get("statusCheckRollup") or {}).get("contexts")) or {}


def _name(c):
    return c.get("name") or c.get("context") or "?"


def _stamp(c):
    """When a context began, to tell a name's newest run from an older one; a check run that has not started has no time and is the newest."""
    if c.get("__typename") == "CheckRun":
        return c.get("startedAt") or c.get("completedAt") or ("" if c.get("status") == "COMPLETED" else "~")
    return c.get("createdAt") or ""


def _key(c):
    """What makes two contexts one and the same check: a rerun replaces the run before it only in the same workflow (or app) and event."""
    if c.get("__typename") != "CheckRun":
        return ("StatusContext", _name(c), None, None, None)
    suite = c.get("checkSuite") or {}
    run = suite.get("workflowRun") or {}
    flow = run.get("workflow") or {}  # by its id: two workflow files can carry one `name:`
    return ("CheckRun", _name(c), flow.get("databaseId") or flow.get("name"), (suite.get("app") or {}).get("slug"), run.get("event"))


def _newest(nodes):
    """The context that speaks for each key (see `_key`), in the order first seen: of the runs that have it, the one that started last. A key
    the newest run of its workflow, app and event lacks is left out: a job that reports only at its run's end (`needs`, `always()`) is not yet
    there, so an older run's result would stand for it (`read` still waits for its name if it is required or nothing is). The newest run is
    the one whose first check run started last (the higher id when equal), since an older run can be started again and keeps its id;
    with only its failed jobs started again the old jobs keep their times, so it stays the older one. A status has no run."""
    def run(c):
        return ((c.get("checkSuite") or {}).get("workflowRun") or {}).get("databaseId") or 0

    first, last = {}, {}
    for c in nodes:
        at = (_key(c)[2:], run(c))
        first[at] = min(_stamp(c), first.get(at, "~"))  # "~": no start time yet, after every time
    for (flow, n), start in first.items():
        last[flow] = max((start, n), last.get(flow, ("", 0)))
    there = {_key(c) for c in nodes if run(c) == last[_key(c)[2:]][1]}
    seen = {}
    for c in nodes:
        key = _key(c)
        if key in there and (key not in seen or _stamp(c) >= _stamp(seen[key])):
            seen[key] = c
    return list(seen.values())


def _label(c, same):
    """The name of a context for a person; with `same` (another context has the name) it says which one: its workflow or app and its event."""
    if not same:
        return _name(c)
    suite = c.get("checkSuite") or {}
    run = suite.get("workflowRun") or {}
    parts = [(run.get("workflow") or {}).get("name") or (suite.get("app") or {}).get("slug"), run.get("event")] if c.get("__typename") == "CheckRun" else ["status"]
    return "%s (%s)" % (_name(c), ", ".join(x for x in parts if x) or "check")


def _base_required(where, base):
    """The set of names the base branch requires to pass (its rulesets' required_status_checks and classic branch protection), read from
    GitHub: a required check that has not reported is not in the PR's rollup, so the rollup alone cannot name it. Classic protection is read
    from the branch itself (`protection.required_status_checks`), which needs read access only. None when anything cannot be read."""
    repo = "repos/%s/%s" % tuple(urllib.parse.quote(x, safe="") for x in where)
    branch = urllib.parse.quote(base or "", safe="")
    if not branch:
        return None
    names = set()
    try:
        for rule in gh.pages("%s/rules/branches/%s" % (repo, branch)):
            if isinstance(rule, dict) and rule.get("type") == "required_status_checks":
                names |= {x["context"] for x in (rule.get("parameters") or {}).get("required_status_checks") or [] if isinstance(x, dict) and x.get("context")}
        got = (gh.api("%s/branches/%s" % (repo, branch)) or {}).get("protection") or {}
        got = got.get("required_status_checks") or {}
        names |= {x for x in got.get("contexts") or [] if isinstance(x, str)}
        names |= {x["context"] for x in got.get("checks") or [] if isinstance(x, dict) and x.get("context")}
    except gh.GhNotArmed:
        raise
    except gh.GhError:
        return None
    return names


def _verdict(c):
    """(passed, pending or failed, the word for a person) of a check run or status context."""
    if c.get("__typename") == "CheckRun":
        if c.get("status") != "COMPLETED":
            return "pending", "running" if c.get("status") == "IN_PROGRESS" else "queued"
        if c.get("conclusion") in PASSED_RUN:
            return "passed", (c.get("conclusion") or "").lower() if c.get("conclusion") != "SUCCESS" else "passed"
        return "failed", "failed (%s)" % (c.get("conclusion") or "no result").lower().replace("_", " ")
    state = c.get("state") or ""
    if state == "SUCCESS":
        return "passed", "passed"
    if state in PENDING_STATUS:
        return "pending", "pending"
    return "failed", "failed (%s)" % (state or "no result").lower()


def _read_pages(where, number):
    """(the PR's first page, every context of it, the largest totalCount any page said, cut, moved): the contexts are read page after page. A
    push in between (another head on a later page) starts the read again from the first page, once; moved is True when the head changed
    again, and cut when moved or a page is still to read."""
    for again in (True, False):
        pr = _get(where, number)
        contexts = _contexts(pr)
        nodes = [c for c in contexts.get("nodes") or [] if isinstance(c, dict)]
        total, more, pages, moved = contexts.get("totalCount") or 0, contexts.get("pageInfo") or {}, 1, False
        while more.get("hasNextPage") and more.get("endCursor") and pages < MAX_PAGES:
            nxt = _get(where, number, more["endCursor"])
            if nxt.get("headRefOid") != pr.get("headRefOid"):
                moved = True
                break
            got = _contexts(nxt)
            nodes += [c for c in got.get("nodes") or [] if isinstance(c, dict)]
            total, more, pages = max(total, got.get("totalCount") or 0), got.get("pageInfo") or {}, pages + 1
        if not moved or not again:
            return pr, nodes, total, moved or bool(more.get("hasNextPage")), moved


def read(number):
    """The facts of PR `number` in the checkout's repository: {number, state, checks: (passed, total) of the checks that count, failed
    and pending (names), truncated, gate: (state, text) or None, required (True when GitHub names a required check), rows (name, counts,
    word) of every check, armed, labels, merge_state, head}. NotFound when GitHub has no such PR."""
    where = gh.origin(os.getcwd())
    if not where:
        raise gh.GhError("the origin of this checkout is not a GitHub repository")
    pr, nodes, total, cut, moved = _read_pages(where, number)
    truncated = cut or total > len(nodes)
    state = {"MERGED": "merged", "CLOSED": "closed"}.get(pr.get("state"), "draft" if pr.get("isDraft") else "open")
    seen = _newest(nodes)
    known = _base_required(where, pr.get("baseRefName"))  # None: cannot be read, so every check counts (fail closed)
    flagged = {_name(c) for c in nodes if c.get("isRequired") is True}  # an older run dropped above still names what is required
    incomplete = known is not None and not flagged <= known  # the PR is held to a name the list lacks: the list is not the whole truth
    required = known if known is not None and not incomplete else set()  # else every check counts
    must = (known or set()) | (flagged if required else {_name(c) for c in nodes})  # but every name that counts still has to report
    names = [_name(c) for c in seen]
    keys = {_key(c) for c in seen}

    def counts(c):
        """A context counts when every check counts, or when its name is required and GitHub does not say this context is not the required one."""
        return not required or (_name(c) in required and c.get("isRequired") is not False)

    gate, passed, failed, pending, rows, met = None, 0, [], [], [], set()
    for c in seen:
        name = _name(c)
        kind, word = _verdict(c)
        label = _label(c, names.count(name) > 1)
        if c.get("context") == GATE and (counts(c) or name not in required):
            gate = ((c.get("state") or "").lower(), " ".join((c.get("description") or "").split()))
            rows.append((label, name in required or c.get("isRequired") is True, word))
            met.add(name)
            continue
        rows.append((label, counts(c), word))
        if counts(c):
            met.add(name)
            if kind == "passed":
                passed += 1
            elif kind == "pending":
                pending.append(label)
            else:
                failed.append(label)
    gone = {_name(c) for c in nodes if counts(c) and _key(c) not in keys}  # dropped by _newest: the same name green elsewhere does not stand for it
    for name in sorted((must - met) | gone):  # required but not reported (or only by a context that is not the required one): pending, never green
        rows.append((name, True, "not reported yet"))
        if name != GATE:  # a gate not posted is already pending
            pending.append(name)
    total = passed + len(pending) + len(failed)
    return {"number": number, "state": state, "checks": (passed, total), "failed": failed, "pending": pending, "gate": gate,
            "truncated": truncated, "required": bool(required), "unread": known is None, "incomplete": incomplete, "moved": moved, "rows": rows, "repo": where, "armed": bool(pr.get("autoMergeRequest")),
            "labels": {(x.get("name") or "").lower() for x in (pr.get("labels") or {}).get("nodes") or [] if isinstance(x, dict)},
            "merge_state": pr.get("mergeStateStatus"), "head": pr.get("headRefOid") or "unknown"}


def line(f):
    gate = "none" if not f["gate"] else "%s: %s" % f["gate"] if f["gate"][1] else f["gate"][0]
    return "PR #%d %s; checks %d/%d; Review gate %s; auto-merge %s; head %s" % (
        f["number"], f["state"], f["checks"][0], f["checks"][1], gate, "on" if f["armed"] else "off", f["head"])


def decide(f):
    """(exit code, outcome) of the first rule that fits, or (None, "still waiting"). Failures come before the owner's move, which
    comes before waiting: a red PR is never left to the owner to find."""
    gate_state, gate_text = f["gate"] or ("", "")
    if f["state"] == "merged":
        return 0, "merged"
    if f["state"] == "closed":
        return 1, "closed, not merged"
    if f["moved"]:  # the head moved again while the pages were read: what was read is of two commits, the next read is fresh
        return None, "still waiting: the head moved while it was read"
    if f["failed"]:
        return 1, "failed: %s" % ", ".join(f["failed"])
    if gate_state in ("failure", "error"):
        return 1, "Review gate %s" % gate_state
    if f["merge_state"] == "DIRTY":
        return 1, "conflict with the base (mergeStateStatus DIRTY)"
    if re.search(r"owner merges", gate_text, re.IGNORECASE):
        return 3, "owner's move: the gate says owner merges"
    if "review" in f["labels"]:
        return 3, "owner's move: the PR has a review label"
    green = ((f["checks"][1] > 0 or f["required"]) and not f["pending"] and not f["truncated"] and f["checks"][0] == f["checks"][1] and gate_state == "success")
    if green and not f["armed"]:
        return 3, "owner's move: all green, not armed"
    return None, "still waiting"


def _passed(what):
    """True when the gate's `what` says a requirement passed. review_gate.describe cuts `what` first to fit 140 characters, so the text
    may end in `...` after a start of one of these (the shortest start that cannot be the start of a reviewer's owed text is 8 characters)."""
    if what == "CI alone" or what.startswith("review record valid"):
        return True
    stem = what[:-3] if what.endswith("...") else None
    return bool(stem) and any(x.startswith(stem) and len(stem) >= (2 if x == "CI alone" else 8) for x in PASSED_WHAT)


def _cell(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def _held(f):
    """True when the PR waits for the owner whatever the checks say: the gate says owner merges, or a `review` label."""
    return bool(re.search(r"owner merges", (f["gate"] or ("", ""))[1], re.IGNORECASE)) or "review" in f["labels"]


def action(f):
    """(what to do, why) in plain words, from the facts of one read."""
    gate_state, gate_text = f["gate"] or ("", "")
    kind = "required check" if f["required"] else "check"
    if f["state"] == "merged":
        return "Merged.", "Nothing is left to do."
    if f["state"] == "closed":
        return "Closed without merging.", "Nothing is left to do unless the PR is reopened."
    if f["failed"]:
        return "A %s is failing: %s." % (kind, ", ".join(f["failed"])), ("Auto-merge does not go through until it passes: fix it and push."
                                                                          if f["armed"] else "Fix it and push.")
    if gate_state in ("failure", "error"):
        return "The Review gate failed.", gate_text or "It gave no reason."
    if f["merge_state"] == "DIRTY":
        return "This PR conflicts with its base branch.", "Update the branch first: nothing else can merge it."
    if _held(f):
        return "Owner merges.", "This PR is held for the owner: the Review gate or a `review` label says so."
    if decide(f)[0] == 3:
        return "Owner merges.", "Every %s and the Review gate passed, and auto-merge is not armed, so the merge is the owner's to press." % kind
    if f["armed"]:
        return "Waiting: auto-merge is armed.", "It merges by itself once the %ss and the Review gate pass." % kind
    return "Waiting.", "The %ss or the Review gate are still pending, and auto-merge is not armed." % kind


def owed(f):
    """What still stands between the PR and its merge, as a list of short phrases (empty when nothing)."""
    if f["state"] in ("merged", "closed"):
        return []
    gate_state, gate_text = f["gate"] or ("", "")
    out = ["%s must pass again" % n for n in f["failed"]] + ["%s must finish" % n for n in f["pending"]]
    if f["truncated"]:
        out.append("some checks could not be read")
    if f["merge_state"] == "DIRTY":
        out.append("the conflict with the base must be resolved")
    if not f["gate"]:
        out.append("the Review gate has not been posted yet")
    elif gate_state != "success":
        m = GATE_TEXT.fullmatch(gate_text)
        what = re.sub(r"(^|; ?)owner merges$", "", m.group("what") if m else gate_text, flags=re.IGNORECASE).strip()
        if what and not _passed(what):  # what the gate says it has seen, not what it still wants
            out.append("Review gate: %s" % what)
    if _held(f):
        out.append("the owner's merge")
    if not f["checks"][1] and not f["required"] and not f["failed"]:
        out.append("no check has reported yet")
    return out


def comment(f):
    """The text of the PR's status comment for the facts of one read: deterministic, so an unchanged state is not written again."""
    head, why = action(f)
    m = GATE_TEXT.fullmatch((f["gate"] or ("", ""))[1])
    rows = sorted(f["rows"], key=lambda r: (r[0] != GATE, not r[1], r[0].lower()))
    lines = [MARKER, "**%s**" % head, "", why, "",
             "- Severity: %s" % (m.group("severity") if m else "unknown" if f["gate"] else "not posted yet"),
             "- Tags: %s" % (m.group("tags") if m and m.group("tags") else "unknown" if f["gate"] and not m else "none"),
             "- Still owed: %s" % ("; ".join(owed(f)) or "nothing"),
             "- State: %s, head %s" % (f["state"], f["head"][:7]), "",
             "| Check | Required | State |", "|---|---|---|"]
    lines += ["| %s | %s | %s |" % (_cell(n), "yes" if req else "no", _cell(word)) for n, req, word in rows]
    if f["unread"]:
        lines += ["", "The checks the base branch requires could not be read from GitHub, so every check counts."]
    elif f["incomplete"]:
        lines += ["", "The list of required checks GitHub gave is incomplete, so every check counts."]
    elif not f["required"] and rows:
        lines += ["", "GitHub names no required check on this PR, so every check counts."]
    return "\n".join(lines + ["", "Kept up to date by `apex pr wait`; this comment is edited in place."]) + "\n"


def post(f):
    """Write the status comment of `f`. A comment that cannot be written is a line on stderr: it never changes what `wait` decided."""
    if f["moved"]:  # a half-read of a superseded head says nothing
        return
    try:
        gh.upsert_comment(f["number"], MARKER, comment(f), repo=f["repo"])
    except gh.GhError as e:
        sys.stderr.write("apex pr: the status comment was not written: %s\n" % e)


def _fail(why, code):
    sys.stderr.write("apex pr: %s\n" % why)
    return code


def main(argv):
    try:
        verb, number, timeout = _parse(argv)
    except Usage as e:
        sys.stderr.write("apex pr: %s\n%s" % (e, USAGE))
        return 2
    poll = util.env_seconds("APEX_PR_POLL_S", POLL_S)
    deadline = time.monotonic() + timeout
    while True:
        try:
            f = read(number)
        except gh.GhNotArmed as e:
            return _fail("NOT RUN, NOT ARMED (%s)" % e, 77)
        except NotFound:
            return _fail("no pull request #%d in this repository" % number, 2)
        except gh.GhError as e:
            return _fail(str(e), 2)
        if verb == "status":
            print(line(f))
            return 0
        code, outcome = decide(f)
        left = deadline - time.monotonic()
        if code is not None or left <= 0:
            post(f)
            print("%s -> %s" % (line(f), outcome))
            return 124 if code is None else code
        time.sleep(min(poll, left))
