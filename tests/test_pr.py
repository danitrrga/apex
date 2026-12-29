#!/usr/bin/env python3
"""`apex pr status N` and `apex pr wait N [--timeout S]`: one GraphQL read of a PR, through the real bin/apex and a fake `gh` on PATH.

The fake answers the one GraphQL read (`gh api --method POST graphql --input -`, the flags of the real `gh api --help` of gh 2.106.0; any
other argument, any path but `graphql` and any query that is not a `query` it refuses) from a scenario file: a list of answers, one per
call, the last one repeating. It logs each call, and, as the real gh does, exits 4 with the "To get started" message when the scenario
says there is no login, and answers `HTTP 502` when told to. The fake answers what the query asks for as the schema names it (`state`,
`isDraft`, `mergedAt`, `headRefOid`, `mergeStateStatus`, `autoMergeRequest`, `labels`, the check runs and status contexts of the head's
`statusCheckRollup`). The real gh was run once by hand against the same query on a merged public pull request (a `wait --timeout 0` of the latest merged pull request of a public repository: `checks 13/13`, exit 0, `-> merged`).

Contract: `status` prints one line (state, checks passed of total, the Review gate's state and text, auto-merge, head) and exits 0.
`wait` prints the same line with its outcome and exits on the first read that decides: 0 merged; 1 a failed check run, a Review gate
failure or error, mergeStateStatus DIRTY, or closed unmerged; 3 the owner's move (the gate text says owner merges, a `review` label, or
every check and the gate green with no auto-merge request); 124 still pending at `--timeout`; 2 a bad N, a PR the read does not find or a
gh that failed; 77 no gh or no login (NOT RUN, NOT ARMED). Nothing here writes to GitHub.

A check counts when GitHub says it is required (`isRequired(pullRequestNumber:)`, on both kinds of context, the Review gate's included), a
name counts once by its newest run, the contexts are paged by their cursor, and with none required every check counts. `wait` leaves the PR's
one status comment (marker `<!-- apex:pr-status -->`, edited in place, never a failure of the exit code); `status` writes nothing. The fake
also answers the comments of PR 7 as the issues API does, and holds the cursor of each read to what the scenario expects.

Seen red before the command existed (every case, `apex: unknown command: pr`, exit 2):
  FAIL: merged: exit: got 2, want 0
Seen red on a planted wait that treats `all green, not armed` as pending (the owner's move missed):
  FAIL: all green, not armed is the owner's move: exit: got 124, want 3
Seen red before the required set, the paging and the comment (44 FAILs, among them):
  FAIL: a failing check that is not required does not stop green: exit: got 1, want 3
  FAIL: a rerun that passed: the older red run of the name is gone: exit: got 1, want 3
  FAIL: two pages, all green: exit, reads: got (124, 1), want (3, 2)
  FAIL: a wait that settles: one comment created: got [], want [('GET', 'repos/{owner}/{repo}/issues/7/comments'), ('POST', ...)]
  FAIL: a comment that cannot be written: the outcome and its exit stand, a line on stderr says so: 1 'PR #7 open; checks 1/3; ...
Review round 1 (F1-F6). The names the base branch requires are read from its rules (and classic protection): one that has not reported is
pending, and when they cannot be read every check counts; a name is one context per workflow (or app) and event; only a comment that starts
with the marker is the status comment; the comment goes to the repository the read used; the gate's row shows its real isRequired. Seen red:
  FAIL: a required check not reported yet (rulesets) holds the PR: pending, not green: exit: got 3, want 124
  FAIL: the required names cannot be read: a gate-only required set never reads green: exit: got 3, want 124
  FAIL: two workflows' jobs of one name: the older red one is not hidden by the newer green one: exit: got 124, want 1
  FAIL: a comment that only quotes the marker: a new comment is created, the quote is untouched: got (['GET', 'PATCH'], {'id': 5, ...
  FAIL: a wait that settles: one comment created, in the repository the read used: got [('GET', 'repos/{owner}/{repo}/issues/7/comments')], want [...'repos/example/toy/...
  FAIL: a Review gate that is not required says so in its row

Review round 2 (G1-G6). Classic protection is read from the branch (read access), a rollup that flags a name the list lacks makes the list
unread, a required name is met only by a context GitHub says is the required one, a passed gate requirement is not "still owed", a push while
paging starts the read again and the largest totalCount holds, and the comment's edge states read true. Seen red:
  FAIL: a required check not reported yet (classic protection, read from the branch) holds the PR: exit: got 3, want 124
  FAIL: a name whose only context is not the required one stays pending: exit: got 3, want 124
  FAIL: owed: a critical PR whose record is valid: got "- Still owed: Review gate: review record valid at abc1234; the owner's merge", want "- Still owed: the owner's merge"
  FAIL: a push during the paging: read again from the first page, and decide on the new head: 124 2 PR #7 open; ...
  FAIL: a later page that counts more contexts than the first: pending, not green: 3 2
  FAIL: a failing check, not armed: the comment does not talk of auto-merge going through
  FAIL: a gate status that does not parse: severity unknown, not 'not posted yet'
  FAIL: waiting with no check reported: it says so, not 'nothing': got '- Still owed: nothing', want '- Still owed: no check has reported yet'
Review round 3 (R1-R3). A list the rollup shows to be incomplete switches the counting to every check but its names still have to report; a
read cut by a head that moved twice decides nothing and writes no comment; a gate text cut to 140 characters still reads as passed. Seen red:
  FAIL: an incomplete list names a check that has not reported: pending, not green: exit: got 3, want 124
  FAIL: a failure on that half-read page is not an outcome, and no comment names the superseded head: 'PR #7 open; ... -> failed: a
  FAIL: owed: a cut record text: got "- Still owed: Review gate: review record va...; the owner's merge", want "- Still owed: the owner's merge"
Seen red on a planted read that keys a check run without its app and counts CANCELLED as passed, not SKIPPED or NEUTRAL (G6, 10 FAILs):
  FAIL: two non-Actions apps with one check name: the older red one is not hidden: exit: got 124, want 1
  FAIL: a cancelled check run fails: exit: got 124, want 1
  FAIL: skipped and neutral runs pass: exit: got 1, want 3

Seen red on a planted read that counts only what is required (nothing required: no check counts): 15 FAILs, the first
  FAIL: a failed check run: exit: got 124, want 1
Seen red on a planted read where the oldest run of a name wins: 8 FAILs, the first
  FAIL: a rerun that passed: the older red run of the name is gone: exit: got 1, want 3
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
s = helpers.Suite()
FAKE = r'''
import json, os, re, sys
a = sys.argv[1:]
sc = json.load(open(os.environ["FAKE_GH"]))
body = sys.stdin.read() if "--input" in a else ""
log = open(sc["log"], "a")
log.write(json.dumps({"argv": a, "body": body}) + "\n")
log.close()
n = sum(1 for x in open(sc["log"]).read().splitlines() if json.loads(x)["argv"][3:4] == ["graphql"])
def fail(msg, code=1):
    sys.stderr.write(msg + "\n"); sys.exit(code)
if sc.get("no_login"):
    fail("To get started with GitHub CLI, please run:  gh auth login", 4)
if a[:2] == ["api", "--method"] and len(a) > 3 and a[3] != "graphql":
    method, path = a[2], a[3]
    if a[4:] not in ([], ["--input", "-"]):
        fail("fake gh: unexpected arguments: %s" % " ".join(a))
    rule = re.fullmatch(r"repos/example/toy/rules/branches/([^/?]+)(\?per_page=(\d+)&page=(\d+))?", path)
    classic = re.fullmatch(r"repos/example/toy/branches/([^/]+)", path)
    if method == "GET" and rule:
        if sc.get("rules_fail"):
            fail("gh: HTTP 403: Resource not accessible by integration")
        if rule.group(1) != "master":
            fail("fake gh: the base branch is master, not %s" % rule.group(1))
        got = [{"type": "pull_request", "parameters": {}}]
        if sc.get("rules"):
            got.append({"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": x} for x in sc["rules"]]}})
        per, page = int(rule.group(3) or 30), int(rule.group(4) or 1)
        print(json.dumps(got[(page - 1) * per:page * per]))
        sys.exit(0)
    if method == "GET" and classic:
        if sc.get("branch_fail"):
            fail("gh: HTTP 500: Server Error")
        if classic.group(1) != "master":
            fail("fake gh: the base branch is master, not %s" % classic.group(1))
        names = sc.get("classic")
        print(json.dumps({"name": "master", "protected": names is not None, "protection": {"enabled": names is not None, "required_status_checks": {
            "enforcement_level": "off" if names is None else "everyone", "contexts": names or [], "checks": [{"context": x, "app_id": None} for x in names or []]}}}))
        sys.exit(0)
    items = json.load(open(sc["comments"]))
    m = re.fullmatch(r"repos/example/toy/issues/(\d+)/comments(\?per_page=(\d+)&page=(\d+))?", path)
    c = re.fullmatch(r"repos/example/toy/issues/comments/(\d+)", path)
    if method != "GET" and sc.get("comment_write_fails"):
        fail("gh: HTTP 403: Resource not accessible by integration", 1)
    if method == "GET" and m and m.group(1) == "7":
        per, page = int(m.group(3) or 30), int(m.group(4) or 1)
        print(json.dumps(items[(page - 1) * per:page * per]))
    elif method == "POST" and m and m.group(1) == "7" and not m.group(2):
        items.append({"id": 100 + len(items), "body": json.loads(body)["body"], "author_association": "OWNER"})
        json.dump(items, open(sc["comments"], "w"))
        print(json.dumps(items[-1]))
    elif method == "PATCH" and c:
        hit = [x for x in items if x["id"] == int(c.group(1))]
        if not hit:
            fail("gh: Not Found (HTTP 404)")
        hit[0]["body"] = json.loads(body)["body"]
        json.dump(items, open(sc["comments"], "w"))
        print(json.dumps(hit[0]))
    else:
        fail("fake gh: this fake answers the comments of PR 7 only: %s %s" % (method, path))
    sys.exit(0)
if a != ["api", "--method", "POST", "graphql", "--input", "-"]:
    fail("fake gh: unexpected arguments: %s" % " ".join(a))
req = json.loads(body)
q = req["query"].lstrip()
if not q.startswith("query"):
    fail("fake gh: this fake answers a query only")
v = req["variables"]
if (v.get("owner"), v.get("name")) != ("example", "toy"):
    fail("gh: Could not resolve to a Repository with the name '%s/%s'. (HTTP 404)" % (v.get("owner"), v.get("name")))
if "afters" in sc and v.get("after") != sc["afters"][min(n, len(sc["afters"])) - 1]:
    fail("fake gh: read %d asked for after=%r, the scenario wants %r" % (n, v.get("after"), sc["afters"][min(n, len(sc["afters"])) - 1]))
ans = sc["answers"][min(n, len(sc["answers"])) - 1]
if ans == "502":
    fail("gh: HTTP 502: Bad Gateway")
pr = ans if v.get("number") == sc["number"] else None
print(json.dumps({"data": {"repository": {"pullRequest": pr}}}))
'''
HEAD = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
d = helpers.mkdtemp("apex-pr-")
GBIN = os.path.join(d, "bin")
helpers.stub(GBIN, "gh", FAKE)
CALLS = os.path.join(d, "calls.log")
NOGH = helpers.git_tools(helpers.mkdtemp("apex-nogh-"))
repo = helpers.toy_repo()
helpers.git(repo, "remote", "add", "origin", "https://github" + ".com/example/toy.git")
nogithub = helpers.toy_repo()
helpers.git(nogithub, "remote", "add", "origin", "https://git.example.org/example/toy.git")


def ts(hour):
    """A time for a fixture, built here so that no date is written in this file: later hours are later."""
    return "%04d-%02d-%02dT%02d:00:00Z" % (2000, 1, 1, hour)


def check(name, state="SUCCESS", status="COMPLETED", req=False, at=ts(0), suite=None):
    """A check run as the query asks for it: `req` is its isRequired, `at` the time it started (a newer run of a name has a later one),
    `suite` the (workflow name, event, app slug) of the check suite it belongs to (None: no suite given), and after them, when the case needs
    them, the workflow run's databaseId and the workflow's (GitHub always gives the workflow one: 1 for `CI`, else 2)."""
    node = {"__typename": "CheckRun", "name": name, "status": status, "conclusion": None if status != "COMPLETED" else state,
            "startedAt": at, "completedAt": at if status == "COMPLETED" else None, "isRequired": req}
    if suite:  # a suite with no workflow and no event is a non-Actions app's: its workflowRun is null
        node["checkSuite"] = {"app": {"slug": suite[2]}, "workflowRun": {"event": suite[1], "workflow": {"name": suite[0], "databaseId": 1 if suite[0] == "CI" else 2}} if suite[0] or suite[1] else None}
        if len(suite) > 3:
            node["checkSuite"]["workflowRun"]["databaseId"] = suite[3]
            node["checkSuite"]["workflowRun"]["workflow"]["databaseId"] = suite[4]
    return node


def status(name, state="SUCCESS", req=False, at=ts(0)):
    return {"__typename": "StatusContext", "context": name, "state": state, "description": "", "createdAt": at, "isRequired": req}


def gate(state, text, req=False):
    return {"__typename": "StatusContext", "context": "Review gate", "state": state, "description": text, "createdAt": ts(0),
            "isRequired": req}


def pull(state="OPEN", draft=False, checks=(), gate_=None, merge_state="CLEAN", armed=True, labels=(), total=None, cursor=None, head=None):
    """The `pullRequest` object of the answer: `checks` the check runs, `gate_` the Review gate's status context (None: none yet),
    `cursor` the `endCursor` of this page when another one follows."""
    nodes = list(checks) + ([gate_] if gate_ else [])
    rollup = {"contexts": {"totalCount": len(nodes) if total is None else total, "pageInfo": {"hasNextPage": cursor is not None, "endCursor": cursor},
                           "nodes": nodes}} if nodes else None
    return {"number": 7, "state": state, "isDraft": draft, "baseRefName": "master", "mergedAt": "T0" if state == "MERGED" else None,
            "headRefOid": head or HEAD, "mergeStateStatus": merge_state, "autoMergeRequest": {"enabledAt": "T0"} if armed else None,
            "labels": {"nodes": [{"name": n} for n in labels]}, "commits": {"nodes": [{"commit": {"statusCheckRollup": rollup}}]}}


OK = [check("lint"), check("All checks")]
GREEN_GATE = gate("SUCCESS", "low [area:docs]: no review owed")


REST = []      # the calls of the last `ask` on the comments of the PR: [method, path, body]
RULES = []     # the paths of the last `ask`'s reads of the base branch's required checks
COMMENTS = []  # the comments of PR 7 after the last `ask`: [{id, body}]


def FIRST():
    """The body of the first comment of PR 7 after the last `ask` (empty when there is none)."""
    return COMMENTS[0]["body"] if COMMENTS else ""


def ask(*argv, answers=None, cwd=None, path=None, comments=(), **extra):
    """(exit, stdout, stderr, the GraphQL reads as [argv, body]) of `apex pr ARGV` in `cwd`; the scenario's answers come in turn, and the
    PR starts with the `comments` (as {id, body}). REST and COMMENTS hold the other calls and the comments left."""
    global REST, RULES, COMMENTS
    if os.path.exists(CALLS):
        os.remove(CALLS)
    flagged = sorted({x.get("name") or x.get("context") for a in answers or [] if isinstance(a, dict)
                      for n in a["commits"]["nodes"] for x in (((n["commit"]["statusCheckRollup"] or {}).get("contexts")) or {}).get("nodes", []) if x.get("isRequired")})
    if not {"rules", "classic", "rules_fail", "branch_fail"} & set(extra):
        extra["rules"] = flagged  # a toy world where the base branch requires what the rollup flags
    sc = dict({"log": CALLS, "number": 7, "answers": answers or [pull()],
               "comments": helpers.write(d, "comments.json", json.dumps(list(comments)))}, **extra)
    env = {"FAKE_GH": helpers.write(d, "scenario.json", json.dumps(sc)), "PATH": path or (GBIN + os.pathsep + os.environ["PATH"]), "APEX_PR_POLL_S": "0.05", "APEX_GH_BACKOFF_S": "0.01"}
    r = helpers.apex(cwd or repo, "pr", *argv, env=env)
    every = [json.loads(x) for x in open(CALLS).read().splitlines()] if os.path.exists(CALLS) else []
    calls = [x for x in every if x["argv"][3:4] == ["graphql"]]
    REST = [[x["argv"][2], x["argv"][3], x["body"]] for x in every if "/issues/" in x["argv"][3]]
    RULES = [x["argv"][3] for x in every if "/rules/" in x["argv"][3] or x["argv"][3].endswith("/branches/master")]
    COMMENTS = json.load(open(sc["comments"]))
    return r.returncode, r.stdout, r.stderr, calls


def wait(label, answers, code, line=None, *argv, **kw):
    got = ask("wait", "7", "--timeout", "0", *argv, answers=answers, **kw)
    s.eq("%s: exit" % label, got[0], code)
    if line:
        s.ok("%s: the line says %r" % (label, line), line in got[1], got[1] + got[2])
    s.ok("%s: one line on stdout" % label, len(got[1].splitlines()) == 1, repr(got[1]))
    return got


# the status line: one line, the fields, exit 0 whatever the PR's state
code, out, err, calls = ask("status", "7", answers=[pull(checks=OK, gate_=GREEN_GATE)])
s.eq("status: exit 0", code, 0)
s.eq("status: one line", len(out.splitlines()), 1)
for field in ("#7", "open", "checks 2/2", "Review gate success", "low [area:docs]: no review owed", "auto-merge on", "head " + HEAD):
    s.ok("status: the line has %r" % field, field in out, out)
code, out, err, calls = ask("status", "7", answers=[pull(draft=True, checks=[check("a"), check("b", "FAILURE")], gate_=gate("PENDING", "waiting for the review"), armed=False)])
s.eq("status of a draft with a failed check: exit 0", code, 0)
for field in ("draft", "checks 1/2", "Review gate pending", "waiting for the review", "auto-merge off"):
    s.ok("status: the line has %r" % field, field in out, out)
code, out, err, calls = ask("status", "7", answers=[pull(checks=OK)])
s.ok("status: no Review gate yet", code == 0 and "Review gate none" in out, out)
code, out, err, calls = ask("status", "7", answers=[pull(state="MERGED", checks=OK, gate_=GREEN_GATE)])
s.ok("status: merged", code == 0 and "merged" in out and "#7 merged" in out, out)
code, out, err, calls = ask("status", "7", answers=[pull(state="CLOSED")])
s.ok("status: closed", code == 0 and "#7 closed" in out, out)

# it only reads, through the one GraphQL path, naming the repository from origin (gh fills no placeholder in a request body)
if s.eq("one read, one call", len(calls), 1):
    body = json.loads(calls[0]["body"])
    s.eq("the read names owner, repository and number", (body["variables"]["owner"], body["variables"]["name"], body["variables"]["number"]), ("example", "toy", 7))
    s.ok("the read is a query, not a mutation", body["query"].lstrip().startswith("query") and "mutation" not in body["query"], body["query"])

# wait: the first read that decides
wait("merged", [pull(state="MERGED", checks=OK, gate_=GREEN_GATE)], 0, "merged")
wait("a failed check run", [pull(checks=[check("lint"), check("All checks", "FAILURE")], gate_=GREEN_GATE)], 1, "failed")
wait("a timed out check run", [pull(checks=[check("All checks", "TIMED_OUT")])], 1)
wait("a failed check run beside a pending one", [pull(checks=[check("a", status="IN_PROGRESS"), check("b", "FAILURE")])], 1)
wait("a Review gate failure", [pull(checks=OK, gate_=gate("FAILURE", "medium [area:app]: a review record is owed"))], 1, "Review gate failure")
wait("a Review gate error", [pull(checks=OK, gate_=gate("ERROR", "the gate could not decide"))], 1, "Review gate error")
wait("a conflict (DIRTY)", [pull(checks=OK, gate_=GREEN_GATE, merge_state="DIRTY")], 1, "conflict")
wait("closed unmerged", [pull(state="CLOSED", checks=OK, gate_=GREEN_GATE)], 1, "closed")
wait("the gate says owner merges", [pull(checks=OK, gate_=gate("PENDING", "critical [area:gate]: owner merges"), armed=False)], 3, "owner merges")
wait("the gate says owner merges, with a check still running", [pull(checks=[check("a", status="IN_PROGRESS")], gate_=gate("PENDING", "critical [area:gate]: owner merges"))], 3)
wait("a `review` label", [pull(checks=OK, gate_=gate("PENDING", "medium [area:app]: a review record is owed"), labels=["review", "area:app"])], 3, "review")
got = wait("all green, not armed is the owner's move", [pull(checks=OK, gate_=GREEN_GATE, armed=False)], 3, "not armed")
wait("all green and armed is still pending", [pull(checks=OK, gate_=GREEN_GATE)], 124, "still waiting")
wait("a check still running is pending", [pull(checks=[check("lint"), check("All checks", status="IN_PROGRESS")], gate_=GREEN_GATE, armed=False)], 124, "still waiting")
wait("no check yet is pending, not green", [pull(gate_=GREEN_GATE, armed=False)], 124)
wait("a gate not seen yet is pending, not green", [pull(checks=OK, armed=False)], 124)
wait("more checks than the read returned is pending, not green", [pull(checks=OK, gate_=GREEN_GATE, armed=False, total=150)], 124)
wait("a draft that is all green and not armed is the owner's move", [pull(draft=True, checks=OK, gate_=GREEN_GATE, armed=False)], 3)

# wait polls again until a read decides, and ends at --timeout
code, out, err, calls = ask("wait", "7", "--timeout", "30", answers=[pull(checks=[check("All checks", status="IN_PROGRESS")], gate_=GREEN_GATE),
                                                                     pull(checks=[check("All checks", status="IN_PROGRESS")], gate_=GREEN_GATE),
                                                                     pull(state="MERGED", checks=OK, gate_=GREEN_GATE)])
s.eq("a pending PR that merges at the third read: exit, reads", (code, len(calls)), (0, 3))
s.eq("a pending PR that merges: one line, the outcome's", len(out.splitlines()), 1)
code, out, err, calls = ask("wait", "7", "--timeout", "6", answers=[pull(checks=[check("All checks", status="IN_PROGRESS")])])
s.ok("a PR pending at the timeout: 124 after more than one read", code == 124 and len(calls) > 1, "exit %s, %d reads" % (code, len(calls)))
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("All checks", status="IN_PROGRESS")])])
s.eq("--timeout 0: one read, 124", (code, len(calls)), (124, 1))

# the required set: only what GitHub says is required decides; with none required every check counts (fail closed)
REQ = [check("All checks", req=True), check("GitGuardian Security Checks", "FAILURE")]
wait("a failing check that is not required does not stop green", [pull(checks=REQ, gate_=gate("SUCCESS", "low [area:docs]: CI alone", req=True), armed=False)], 3, "not armed")
wait("a pending check that is not required does not hold green back", [pull(checks=[check("All checks", req=True), check("CodeRabbit", status="IN_PROGRESS")], gate_=GREEN_GATE, armed=False)], 3, "not armed")
wait("nothing marked required: every failing check counts", [pull(checks=[check("All checks"), check("GitGuardian Security Checks", "FAILURE")], gate_=GREEN_GATE)], 1, "GitGuardian")
wait("a required check that fails", [pull(checks=[check("All checks", "FAILURE", req=True), check("lint")], gate_=GREEN_GATE)], 1, "failed: All checks")
wait("a required check still running is pending", [pull(checks=[check("All checks", status="IN_PROGRESS", req=True), check("lint")], gate_=GREEN_GATE, armed=False)], 124)
wait("the base branch requires the Review gate alone, and a failing check beside it does not count", [pull(checks=[check("lint", "FAILURE")], gate_=gate("SUCCESS", "low [area:docs]: CI alone", req=True), armed=False)], 3, "not armed", rules=["Review gate"])
wait("a failed required status context", [pull(checks=[check("All checks", req=True), status("ci/legacy", "FAILURE", req=True)], gate_=GREEN_GATE)], 1, "ci/legacy")
wait("a Review gate failure still stops it when the gate is not required", [pull(checks=REQ, gate_=gate("FAILURE", "medium [area:app]: a review record is owed"))], 1, "Review gate failure")
code, out, err, calls = ask("status", "7", answers=[pull(checks=REQ, gate_=GREEN_GATE)])
s.ok("status: checks count the required ones only", "checks 1/1" in out, out)
code, out, err, calls = ask("status", "7", answers=[pull(checks=[check("a"), check("b", "FAILURE")], gate_=GREEN_GATE)])
s.ok("status: with none required every check counts", "checks 1/2" in out, out)
body = json.loads(calls[0]["body"])
s.ok("the read asks isRequired(pullRequestNumber:) of both kinds of context", body["query"].count("isRequired(pullRequestNumber: $number)") == 2, body["query"])

# the newest run of a name decides, whatever the order GitHub lists them in
OLD, NEW = ts(0), ts(1)
wait("a rerun that passed: the older red run of the name is gone", [pull(checks=[check("All checks", "FAILURE", req=True, at=OLD), check("All checks", req=True, at=NEW)], gate_=GREEN_GATE, armed=False)], 3, "not armed")
wait("the same, newest listed first", [pull(checks=[check("All checks", req=True, at=NEW), check("All checks", "FAILURE", req=True, at=OLD)], gate_=GREEN_GATE, armed=False)], 3, "not armed")
wait("a rerun that failed: the older green run does not hide it", [pull(checks=[check("All checks", req=True, at=OLD), check("All checks", "FAILURE", req=True, at=NEW)], gate_=GREEN_GATE)], 1, "failed: All checks")
wait("a rerun not started yet (no time) is the newest, so pending", [pull(checks=[check("All checks", req=True, at=OLD), dict(check("All checks", status="QUEUED", req=True), startedAt=None)], gate_=GREEN_GATE, armed=False)], 124)
code, out, err, calls = ask("status", "7", answers=[pull(checks=[check("All checks", "FAILURE", req=True, at=OLD), check("All checks", req=True, at=NEW)], gate_=GREEN_GATE)])
s.ok("status: a name counts once", "checks 1/1" in out, out)

# a required check that has not reported yet is not in the rollup: the names the base branch requires come from GitHub's rules (and classic
# protection) and a name that is absent is pending; when they cannot be read every check counts
GATE_REQ = gate("SUCCESS", "low [area:docs]: CI alone", req=True)
RUN = check("lint", status="IN_PROGRESS")
code, out, err, calls = wait("a required check not reported yet (rulesets) holds the PR: pending, not green", [pull(checks=[RUN], gate_=GATE_REQ, armed=False)], 124, "still waiting", rules=["All checks", "Review gate"])
s.ok("the read asked the base branch's rules, then its classic protection", RULES == ["repos/example/toy/rules/branches/master?per_page=100&page=1", "repos/example/toy/branches/master"], repr(RULES))
wait("a required check not reported yet (classic protection, read from the branch) holds the PR", [pull(checks=[check("lint")], gate_=GATE_REQ, armed=False)], 124, classic=["All checks", "Review gate"])
wait("the branch cannot be read: every check counts, a running one holds the PR", [pull(checks=[RUN], gate_=GATE_REQ, armed=False)], 124, branch_fail=True)
wait("the branch cannot be read: a failing check counts", [pull(checks=[check("lint", "FAILURE")], gate_=GATE_REQ, armed=False)], 1, "lint", branch_fail=True)
wait("a required check that did report, beside a running check that is not required, is green", [pull(checks=[check("All checks", req=True), RUN], gate_=GATE_REQ, armed=False)], 3, "not armed", rules=["All checks", "Review gate"])
wait("a required name that is absent while the others passed is pending", [pull(checks=[check("All checks", req=True)], gate_=GATE_REQ, armed=False)], 124, rules=["All checks", "Review gate", "Docs"])
wait("the required names cannot be read: a running check counts, so pending", [pull(checks=[RUN], gate_=GATE_REQ, armed=False)], 124, rules_fail=True)
wait("the required names cannot be read: a failing check counts too", [pull(checks=[check("lint", "FAILURE")], gate_=GATE_REQ, armed=False)], 1, "lint", rules_fail=True)
wait("the required names cannot be read: a gate-only required set never reads green", [pull(gate_=GATE_REQ, armed=False)], 124, rules_fail=True)
wait("the required names cannot be read: everything that passed is green", [pull(checks=[check("lint"), check("All checks")], gate_=GATE_REQ, armed=False)], 3, "not armed", rules_fail=True)
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[RUN], gate_=GATE_REQ, armed=False)], rules_fail=True)
s.ok("the comment says the required checks could not be read", "could not be read" in FIRST().lower() and "every check counts" in FIRST().lower(), FIRST())
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[RUN], gate_=GATE_REQ, armed=False)], rules=["All checks", "Review gate"])
s.ok("the comment lists the required check that has not reported, as pending", "| All checks | yes | not reported yet |" in FIRST() and "All checks must finish" in FIRST(), FIRST())

# a name is one context only per workflow (or app) and event: two workflows' jobs of one name, a push run and a pull_request run, a check run
# and a status of one name are not each other's reruns
CI, DOCS = ("CI", "pull_request", "github-actions"), ("Docs", "pull_request", "github-actions")
wait("two workflows' jobs of one name: the older red one is not hidden by the newer green one", [pull(checks=[check("build", "FAILURE", at=OLD, suite=CI), check("build", at=NEW, suite=DOCS)], gate_=GREEN_GATE)], 1, "build")
wait("a push run that failed and a pull_request run that passed: both are read", [pull(checks=[check("build", "FAILURE", at=OLD, suite=("CI", "push", "github-actions")), check("build", at=NEW, suite=CI)], gate_=GREEN_GATE)], 1, "build")
wait("a check run and a status of one name: the older red status is not hidden", [pull(checks=[status("build", "FAILURE", at=OLD), check("build", at=NEW)], gate_=GREEN_GATE)], 1, "build")
wait("a rerun in the same workflow and event still replaces its older run", [pull(checks=[check("build", "FAILURE", at=OLD, suite=CI), check("build", at=NEW, suite=CI)], gate_=GREEN_GATE, armed=False)], 3, "not armed")
wait("the same name, both runs green, in two workflows: both pass", [pull(checks=[check("build", at=OLD, suite=CI), check("build", at=NEW, suite=DOCS)], gate_=GREEN_GATE, armed=False)], 3, "checks 2/2")
code, out, err, calls = ask("status", "7", answers=[pull(checks=[check("build", at=OLD, suite=CI)], gate_=GREEN_GATE)])
body = json.loads(calls[0]["body"])
s.ok("the read asks each check run's workflow, app and event", all(x in body["query"] for x in ("checkSuite", "app { slug }", "workflowRun { databaseId event workflow { databaseId name } }")), body["query"])
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("build", "FAILURE", at=OLD, suite=CI), check("build", at=NEW, suite=DOCS)], gate_=GREEN_GATE)])
s.ok("the table tells two rows of one name apart", "| build (CI, pull_request) |" in FIRST() and "| build (Docs, pull_request) |" in FIRST(), FIRST())

# of one workflow's runs at the commit only the newest one's check runs count: a job of it that reports at its end (`All checks`) is not there yet.
# Seen red:
#   FAIL: an older run's red check beside a newer run still going: pending: exit: got 1, want 124
def ran(run, workflow=1, event="pull_request"):
    return ("CI", event, "github-actions", run, workflow)


BIG = 50000000000  # run ids are past 32 bits
STALE = check("All checks", "FAILURE", req=True, suite=ran(BIG))
GOING = check("build", status="IN_PROGRESS", suite=ran(BIG + 1))
wait("an older run's red check beside a newer run still going: pending", [pull(checks=[STALE, GOING], gate_=GATE_REQ)], 124, "still waiting", rules=["All checks", "Review gate"])
wait("an older run that started later is still the older one", [pull(checks=[check("build", suite=ran(BIG)), dict(STALE, startedAt=ts(2)), dict(GOING, startedAt=ts(1))], gate_=GATE_REQ)], 124, "still waiting", rules=["All checks", "Review gate"])
wait("the newest run's own red check counts", [pull(checks=[STALE, check("build", "FAILURE", req=True, suite=ran(BIG + 1))], gate_=GATE_REQ)], 1, "failed: build", rules=["All checks", "Review gate", "build"])
wait("another workflow of the same name is not an older run", [pull(checks=[STALE, check("build", suite=ran(BIG + 1, workflow=2))], gate_=GATE_REQ)], 1, "failed: All checks")
wait("another event's run is not an older run", [pull(checks=[STALE, check("build", suite=ran(BIG + 1, event="push"))], gate_=GATE_REQ)], 1, "failed: All checks")
# a name both runs have is read from the one that started last: an older run that somebody starts again counts
# Seen red:
#   FAIL: an older run's check started again and red beside a newer green one: exit: got 3, want 1
#   FAIL: a cancelled check of the newest run beside a later green one of an older run: passed: exit: got 1, want 3
wait("an older run's check started again and red beside a newer green one", [pull(checks=[dict(STALE, startedAt=ts(2)), check("All checks", req=True, at=ts(1), suite=ran(BIG + 1))], gate_=GATE_REQ, armed=False)], 1, "failed: All checks")
wait("a cancelled check of the newest run beside a later green one of an older run: passed", [pull(checks=[check("All checks", req=True, at=ts(2), suite=ran(BIG)), check("All checks", "CANCELLED", req=True, at=ts(1), suite=ran(BIG + 1))], gate_=GATE_REQ, armed=False)], 3, "not armed")

# the newest run is the one whose first check run started last, so a run started again counts even with a check only it has
# Seen red:
#   FAIL: the newest run cancelled, an older one started again and red: exit: got 124, want 1
#   FAIL: the newest run cancelled, an older one started again and green: exit: got 124, want 3
CUT = check("build", "CANCELLED", at=ts(1), suite=ran(BIG + 1))
AGAIN = check("build", at=ts(2), suite=ran(BIG))
RULED = ["All checks", "Review gate"]
wait("the newest run cancelled, an older one started again and red", [pull(checks=[AGAIN, dict(STALE, startedAt=ts(3)), CUT], gate_=GATE_REQ, armed=False)], 1, "failed: All checks", rules=RULED)
wait("the newest run cancelled, an older one started again and green", [pull(checks=[AGAIN, check("All checks", req=True, at=ts(3), suite=ran(BIG)), CUT], gate_=GATE_REQ, armed=False)], 3, "not armed", rules=RULED)
wait("a queued job with no start time beside a finished older run: pending", [pull(checks=[AGAIN, check("All checks", req=True, at=ts(3), suite=ran(BIG)), dict(check("build", status="QUEUED", suite=ran(BIG + 1)), startedAt=None)], gate_=GATE_REQ, armed=False)], 124, "still waiting", rules=RULED)

# the required names unread: a name only the older run reported, flagged as required, still has to report
# Seen red:
#   FAIL: a required name only the older run reported, the rules unreadable: pending: exit: got 3, want 124
wait("a required name only the older run reported, the rules unreadable: pending", [pull(checks=[STALE, check("build", suite=ran(BIG + 1))], gate_=GATE_REQ, armed=False)], 124, "still waiting", rules_fail=True)

# nothing required: every check counts, so a name only the older run reported still has to report
# Seen red:
#   FAIL: nothing required, a name only the older run reported: pending: exit: got 3, want 124
wait("nothing required, a name only the older run reported: pending", [pull(checks=[check("All checks", "FAILURE", suite=ran(BIG)), check("build", suite=ran(BIG + 1))], gate_=GREEN_GATE, armed=False)], 124, "still waiting", rules=[])

# the same name green on another event does not stand for the one only the older run reported
# Seen red:
#   FAIL: nothing required, a dropped name is green on another event: pending: exit: got 3, want 124
PUSHED = [check(n, suite=ran(BIG, event="push")) for n in ("build", "All checks")]
wait("nothing required, a dropped name is green on another event: pending", [pull(checks=PUSHED + [check("All checks", "FAILURE", suite=ran(BIG + 1)), check("build", suite=ran(BIG + 2))], gate_=GREEN_GATE, armed=False)], 124, "still waiting", rules=[])

# two workflow files of one `name:` are two workflows
# Seen red:
#   FAIL: two workflow files of one name: the older red one is not hidden by the newer green one: exit: got 3, want 1
wait("two workflow files of one name: the older red one is not hidden by the newer green one", [pull(checks=[check("build", "FAILURE", at=OLD, suite=ran(BIG)), check("build", at=NEW, suite=ran(BIG + 1, workflow=2))], gate_=GREEN_GATE, armed=False)], 1, "failed: build")

# the gate's row shows whether GitHub requires it
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK, gate_=GREEN_GATE, armed=False)], rules=["All checks"])
s.ok("a Review gate that is not required says so in its row", "| Review gate | no | passed |" in FIRST(), FIRST())
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK, gate_=GATE_REQ, armed=False)], rules=["All checks", "Review gate"])
s.ok("a Review gate that is required says so in its row", "| Review gate | yes | passed |" in FIRST(), FIRST())

# only a comment that starts with the marker is the status comment: a review record that quotes the marker is left alone
QUOTE = {"id": 5, "body": "Reviewed.\n> <!-- apex:pr-status -->\n> **Owner merges.**\nthe table above is stale"}
code, out, err, calls = ask("wait", "7", "--timeout", "0", comments=[QUOTE], answers=[pull(checks=OK, gate_=GREEN_GATE, armed=False)])
s.eq("a comment that only quotes the marker: a new comment is created, the quote is untouched", ([r[0] for r in REST], COMMENTS[0], len(COMMENTS)), (["GET", "POST"], QUOTE, 2))

# review round 2 (G1-G6)
# G1: the rollup flags a name the base branch's list lacks: that list is not the whole truth, so it is treated as unread
wait("the rollup flags a required name the list lacks: every check counts, so a failing one stops it", [pull(checks=[check("Docs", req=True), check("x", "FAILURE")], gate_=GREEN_GATE)], 1, "x", rules=["All checks"])
# G2: a required name is satisfied only by a context of that name that GitHub says is required
wait("a name whose only context is not the required one stays pending", [pull(checks=[check("All checks")], gate_=GATE_REQ, armed=False)], 124, "still waiting", rules=["All checks", "Review gate"])
wait("a failing context that is not the required one is not a failure of the required name", [pull(checks=[check("All checks", "FAILURE")], gate_=GATE_REQ, armed=False)], 124, "still waiting", rules=["All checks", "Review gate"])
wait("a context that is not the required one does not hide the one that is, and is not counted", [pull(checks=[check("All checks", req=True), check("All checks", "FAILURE", suite=(None, None, "other-app"))], gate_=GATE_REQ, armed=False)], 3, "checks 1/1", rules=["All checks", "Review gate"])
wait("a Review gate status that is not the required one does not stand for the gate", [pull(gate_=gate("SUCCESS", "low [area:docs]: CI alone"), armed=False)], 124, "Review gate none", rules=["Review gate"])
# G3: a requirement that passed is not still owed (the descriptions are the ones gate/review_gate.py posts)
def OWED():
    return next((x for x in FIRST().splitlines() if x.startswith("- Still owed:")), "")
for label, desc, labels, want in [
        ("a critical PR whose record is valid", "critical [area:gate, area:app]: review record valid at abc1234; owner merges", (), "- Still owed: the owner's merge"),
        ("a low PR with a review label", "low [area:docs]: CI alone; owner merges", ("review",), "- Still owed: the owner's merge"),
        ("a medium PR with a record owed", "medium [area:app]: no review record", (), "- Still owed: Review gate: no review record"),
        ("a high PR with a record owed and the owner's merge", "high [area:app]: malformed record: not JSON; owner merges", (), "- Still owed: Review gate: malformed record: not JSON; the owner's merge")]:
    code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK, gate_=gate("PENDING", desc), labels=labels, armed=False)])
    s.eq("owed: " + label, OWED(), want)
# G4: a push while the pages are read starts the read again; the largest totalCount of the pages is the one to hold to
HEAD2, HEAD3 = "b" * 40, "c" * 40
code, out, err, calls = ask("wait", "7", "--timeout", "0", afters=[None, "c1", None], answers=[
    pull(checks=[check("a")], cursor="c1", total=3, armed=False),
    pull(checks=[check("b")], gate_=GREEN_GATE, total=3, armed=False, head=HEAD2),
    pull(checks=[check("a"), check("b")], gate_=GREEN_GATE, total=3, armed=False, head=HEAD2)])
s.ok("a push during the paging: read again from the first page, and decide on the new head", code == 3 and len(calls) == 3 and "head " + HEAD2 in out, "%s %d %s" % (code, len(calls), out))
code, out, err, calls = ask("wait", "7", "--timeout", "0", afters=[None, "c1", None, "c9"], answers=[
    pull(checks=[check("a")], cursor="c1", total=3, armed=False), pull(checks=[check("b")], gate_=GREEN_GATE, total=3, head=HEAD2),
    pull(checks=[check("a", "FAILURE")], cursor="c9", total=3, armed=False, head=HEAD2), pull(checks=[check("b")], gate_=GREEN_GATE, total=3, head=HEAD3)])
s.ok("pushes again while it reads again: read once more only, then pending", code == 124 and len(calls) == 4, "%s %d" % (code, len(calls)))
s.ok("a failure on that half-read page is not an outcome, and no comment names the superseded head", "failed" not in out and not COMMENTS and not REST, "%r %r" % (out, COMMENTS))
code, out, err, calls = ask("wait", "7", "--timeout", "0", afters=[None, "c1"], answers=[
    pull(checks=[check("a"), check("b")], gate_=GREEN_GATE, cursor="c1", total=3, armed=False), pull(checks=[check("c")], total=5, armed=False)])
s.ok("a later page that counts more contexts than the first: pending, not green", code == 124 and len(calls) == 2, "%s %d" % (code, len(calls)))
# G5: the comment in the edge states
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("All checks", "FAILURE", req=True)], gate_=GREEN_GATE, armed=False)])
s.ok("a failing check, not armed: the comment does not talk of auto-merge going through", "auto-merge does not go through" not in FIRST().lower() and "required check is failing" in FIRST().lower(), FIRST())
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("All checks", "FAILURE", req=True)], gate_=GREEN_GATE, armed=True)])
s.ok("a failing check, armed: it does", "auto-merge does not go through" in FIRST().lower(), FIRST())
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK, gate_=gate("ERROR", "the gate could not decide: boom"))])
s.ok("a gate status that does not parse: severity unknown, not 'not posted yet'", "- Severity: unknown" in FIRST() and "not posted yet" not in FIRST() and "could not decide" in OWED(), FIRST())
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK)])
s.ok("no gate status at all: severity not posted yet", "- Severity: not posted yet" in FIRST(), FIRST())
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(gate_=GREEN_GATE)])
s.eq("waiting with no check reported: it says so, not 'nothing'", OWED(), "- Still owed: no check has reported yet")
# G6: non-Actions apps (no workflow run), a cancelled run, skipped and neutral ones
APPX, APPY = (None, None, "app-x"), (None, None, "app-y")
wait("two non-Actions apps with one check name: the older red one is not hidden", [pull(checks=[check("build", "FAILURE", at=OLD, suite=APPX), check("build", at=NEW, suite=APPY)], gate_=GREEN_GATE)], 1, "build (app-x)")
wait("two non-Actions apps with one check name, both green: both pass", [pull(checks=[check("build", at=OLD, suite=APPX), check("build", at=NEW, suite=APPY)], gate_=GREEN_GATE, armed=False)], 3, "checks 2/2")
wait("a cancelled check run fails", [pull(checks=[check("x", "CANCELLED")], gate_=GREEN_GATE)], 1, "failed: x")
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("a", "SKIPPED"), check("b", "NEUTRAL"), check("c", "CANCELLED")], gate_=GREEN_GATE, armed=False)])
s.ok("the table says skipped, neutral and cancelled in words", all(x in FIRST() for x in ("| a | yes | skipped |", "| b | yes | neutral |", "| c | yes | failed (cancelled) |")), FIRST())
wait("skipped and neutral runs pass", [pull(checks=[check("a", "SKIPPED"), check("b", "NEUTRAL")], gate_=GREEN_GATE, armed=False)], 3, "checks 2/2")

# review round 3 (R1-R3)
# R1: a list that is incomplete (the rollup flags a name it lacks) switches the counting, but its names still have to report
LINT_REQ = check("lint", req=True)
wait("an incomplete list names a check that has not reported: pending, not green", [pull(checks=[LINT_REQ], gate_=GATE_REQ, armed=False)], 124, "still waiting", rules=["All checks", "Review gate"])
wait("an incomplete list, every name reported and passed: green", [pull(checks=[LINT_REQ, check("All checks", req=True)], gate_=GATE_REQ, armed=False)], 3, "not armed", rules=["All checks", "Review gate"])
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[LINT_REQ], gate_=GATE_REQ, armed=False)], rules=["All checks", "Review gate"])
s.ok("the comment lists the name that has not reported, and says the list is incomplete, not unread",
     "| All checks | yes | not reported yet |" in FIRST() and "incomplete, so every check counts" in FIRST() and "could not be read" not in FIRST(), FIRST())
# R2: a read cut by a head that moved is no outcome (done above, in the paging cases)
# R3: the gate's text is cut to 140 characters, "what" first
for label, desc, want in [
        ("a cut record text", "critical [area:gate, area:app]: review record va...; owner merges", "- Still owed: the owner's merge"),
        ("a cut CI alone", "low [area:docs]: CI al...; owner merges", "- Still owed: the owner's merge"),
        ("a cut text that was owed", "high [area:app]: reviewer 1 (opus): its sess...; owner merges", "- Still owed: Review gate: reviewer 1 (opus): its sess...; the owner's merge")]:
    code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK, gate_=gate("PENDING", desc), armed=False)])
    s.eq("owed: " + label, OWED(), want)

# paging: the contexts are read page after page by their cursor, and a page that is missing is pending, never green
code, out, err, calls = ask("wait", "7", "--timeout", "0", afters=[None, "c1"], answers=[pull(checks=[check("All checks", req=True)], cursor="c1", total=3, armed=False),
                                                                                       pull(checks=[check("lint")], gate_=GREEN_GATE, total=3)])
s.eq("two pages, all green: exit, reads", (code, len(calls)), (3, 2))
code, out, err, calls = ask("wait", "7", "--timeout", "0", afters=[None, "c1"], answers=[pull(checks=[check("All checks", req=True)], cursor="c1", total=3),
                                                                                       pull(checks=[check("lint", "FAILURE", req=True)], gate_=GREEN_GATE, total=3)])
s.eq("a required check that fails on page two is seen: exit, reads", (code, len(calls)), (1, 2))
code, out, err, calls = ask("wait", "7", "--timeout", "0", afters=[None, "c1", "c2"], answers=[pull(checks=[check("a%d" % i)], cursor="c%d" % (i + 1), total=3, armed=False) for i in (0, 1)] +
                                                                              [pull(checks=[check("a2")], gate_=GREEN_GATE, total=3)])
s.eq("three pages: exit, reads", (code, len(calls)), (3, 3))
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=OK, gate_=GREEN_GATE, armed=False, cursor="")])
s.ok("a next page with no cursor is pending, not green, and not looped on", code == 124 and len(calls) == 1, "%s %d" % (code, len(calls)))
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("a")], gate_=GREEN_GATE, armed=False, cursor="more")])
s.ok("pages with no end stop at a bound: pending", code == 124 and 1 < len(calls) <= 20, "%s %d" % (code, len(calls)))

# the status comment: `wait` leaves one, found again by its marker, updated in place; `status` writes nothing
MARK = "<!-- apex:pr-status -->"
BUSY = [check("All checks", req=True), check("GitGuardian Security Checks", "FAILURE"), check("CodeRabbit", status="IN_PROGRESS")]
OWNER = gate("PENDING", "critical [area:gate, area:app]: owner merges", req=True)
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=BUSY, gate_=OWNER, armed=False)])
s.eq("a wait that settles: one comment created, in the repository the read used", [(r[0], r[1].split("?")[0]) for r in REST], [("GET", "repos/example/toy/issues/7/comments"), ("POST", "repos/example/toy/issues/7/comments")])
s.eq("the comment is one, with the marker", (len(COMMENTS), bool(COMMENTS) and COMMENTS[0]["body"].startswith(MARK)), (1, True))
text = COMMENTS[0]["body"] if COMMENTS else ""
for field in ("owner merges", "critical", "area:gate", "area:app", "Still owed", "| All checks | yes |", "| GitGuardian Security Checks | no | failed", "| CodeRabbit | no | running", "| Review gate | yes | pending"):
    s.ok("the comment has %r" % field, field.lower() in text.lower(), text)
s.eq("wait still prints its one line, and the comment is not on stdout", (len(out.splitlines()), "apex:pr-status" in out), (1, False))
mine = {"id": 100, "body": text, "author_association": "OWNER"}
other = {"id": 5, "body": "looks good to me"}
code, out, err, calls = ask("wait", "7", "--timeout", "0", comments=[other, mine], answers=[pull(checks=BUSY, gate_=OWNER, armed=False)])
s.eq("the same answer again: the comment is read, not written", [r[0] for r in REST], ["GET"])
code, out, err, calls = ask("wait", "7", "--timeout", "0", comments=[other, mine], answers=[pull(checks=[check("All checks", "FAILURE", req=True)], gate_=OWNER)])
s.eq("a new state: the same comment is edited in place", [r[0] for r in REST], ["GET", "PATCH"])
s.ok("the PATCH names the comment of the marker", len(REST) > 1 and REST[1][1].endswith("issues/comments/100"), repr(REST))
s.eq("and no other comment changed or appeared", (len(COMMENTS), COMMENTS[0]["body"] if COMMENTS else None), (2, "looks good to me"))
text = COMMENTS[1]["body"] if len(COMMENTS) > 1 else ""
s.ok("it says a required check is failing", "required check is failing" in text.lower() and "All checks" in text, text)
for label, answers, argv, words in [
        ("auto-merge armed", [pull(checks=[check("All checks", status="IN_PROGRESS", req=True)], gate_=GREEN_GATE)], ("--timeout", "0"), ["auto-merge is armed", "running", "waiting"]),
        ("waiting, not armed", [pull(checks=[check("All checks", status="IN_PROGRESS", req=True)], gate_=GREEN_GATE, armed=False)], ("--timeout", "0"), ["waiting", "not armed"]),
        ("owner merges, all green", [pull(checks=OK, gate_=GREEN_GATE, armed=False)], ("--timeout", "0"), ["owner merges", "auto-merge is not armed"]),
        ("a gate that is owed", [pull(checks=OK, gate_=gate("PENDING", "medium [area:app]: no review record at the head"), labels=["review"])], ("--timeout", "0"), ["owner merges", "medium", "no review record at the head"]),
        ("a conflict", [pull(checks=OK, gate_=GREEN_GATE, merge_state="DIRTY")], ("--timeout", "0"), ["conflict"]),
        ("a Review gate failure", [pull(checks=OK, gate_=gate("FAILURE", "medium [area:app]: a review record is owed"))], ("--timeout", "0"), ["review gate", "failed", "a review record is owed"]),
        ("merged", [pull(state="MERGED", checks=OK, gate_=GREEN_GATE)], ("--timeout", "0"), ["merged"]),
        ("closed", [pull(state="CLOSED")], ("--timeout", "0"), ["closed"])]:
    code, out, err, calls = ask("wait", "7", *argv, answers=answers)
    body = COMMENTS[0]["body"] if COMMENTS else ""
    s.ok("%s: the comment says %s" % (label, words), bool(COMMENTS) and all(w in body.lower() for w in words), body)
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("a"), check("b", "FAILURE")], gate_=GREEN_GATE)])
text = COMMENTS[0]["body"] if COMMENTS else ""
s.ok("nothing required: the comment says every check counts, and each shows yes", "every check counts" in text.lower() and "| b | yes | failed" in text, text)
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=[check("we|ird\nname", req=True)], gate_=GREEN_GATE)])
text = COMMENTS[0]["body"] if COMMENTS else ""
s.ok("a name with a pipe or a newline keeps the table's rows whole", "| we\\|ird name | yes |" in text, text)
code, out, err, calls = ask("status", "7", answers=[pull(checks=BUSY, gate_=OWNER)])
s.eq("status writes nothing and reads no comment", (REST, COMMENTS), ([], []))
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=[pull(checks=BUSY, gate_=OWNER)], comment_write_fails=True)
s.ok("a comment that cannot be written: the outcome and its exit stand, a line on stderr says so", code == 3 and "owner" in out and "comment" in err and "403" in err, "%s %r %r" % (code, out, err))
code, out, err, calls = ask("wait", "7", "--timeout", "0", answers=["502"])
s.eq("a read that fails writes no comment", (code, REST), (2, []))

# a transient failure of the read is retried, as every gh read is
code, out, err, calls = ask("status", "7", answers=["502", pull(state="MERGED")])
s.eq("a read that fails once with HTTP 502 is answered", (code, len(calls)), (0, 2))

# usage and errors
for label, argv in [("a non-number N", ("status", "seven")), ("no N", ("status",)), ("0", ("status", "0")), ("a negative N", ("status", "-3")),
                    ("wait, a non-number N", ("wait", "7x")), ("a non-number timeout", ("wait", "7", "--timeout", "soon")),
                    ("a negative timeout", ("wait", "7", "--timeout", "-1")), ("an unknown option", ("status", "7", "--now")), ("an unknown verb", ("later", "7"))]:
    code, out, err, calls = ask(*argv)
    s.eq("%s: exit 2, no call" % label, (code, calls), (2, []))
    s.ok("%s: says what it wants" % label, "usage: apex pr" in err or "apex pr" in err, err)
code, out, err, calls = ask("status", "8")
s.ok("a PR the read does not find: exit 2, says so", code == 2 and "no pull request #8" in err, "%s %r" % (code, err))
code, out, err, calls = ask("wait", "8", "--timeout", "0")
s.eq("wait for a PR the read does not find: exit 2", code, 2)
code, out, err, calls = ask("status", "7", answers=["502"])
s.ok("a gh that fails on every try: exit 2, says gh's reason, 3 tries", code == 2 and "502" in err and len(calls) == 3, "%s %r %d" % (code, err, len(calls)))
code, out, err, calls = ask("status", "7", cwd=nogithub)
s.ok("an origin that is not on GitHub: exit 2, no call", code == 2 and calls == [] and "GitHub" in err, "%s %r" % (code, err))

# no gh, no login: NOT RUN, NOT ARMED
code, out, err, calls = ask("status", "7", path=NOGH)
s.ok("no gh: exit 77, NOT RUN, NOT ARMED", code == 77 and "NOT RUN, NOT ARMED" in err, "%s %r" % (code, err))
code, out, err, calls = ask("wait", "7", "--timeout", "0", path=NOGH)
s.eq("wait with no gh: exit 77", code, 77)
code, out, err, calls = ask("status", "7", no_login=True)
s.ok("no login: exit 77, one call", code == 77 and "NOT RUN, NOT ARMED" in err and len(calls) == 1, "%s %r %d" % (code, err, len(calls)))

# the help line is in the listing
r = helpers.apex(repo, "pr", "--help")
s.ok("apex pr --help lists status and wait", r.returncode == 0 and "pr status" in r.stdout and "pr wait" in r.stdout, r.stdout + r.stderr)
r = helpers.apex(repo, "project", "state")
s.ok("the retired `project state` points at `apex pr status N`", r.returncode == 2 and "apex pr status" in r.stderr, r.stdout + r.stderr)
s.done()
