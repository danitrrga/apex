#!/usr/bin/env python3
"""`apex card` (02.4 T2): a card is shown once and again only when there is something new, a title cannot break the page, the words of the lead reach their wave,
and without a chat of Orca nothing happens.

A toy repository holds the plans and the run files, and a folder of its own stands for the chat.

Seen red before the command: FAIL: the waves that need words are said on stderr: 'apex: unknown command: card...'
Seen red on variants of commands/card.py:
  nothing remembered:                              FAIL: a second call with no new wave = a card, want nothing
  a title put into the page as it is:              FAIL: a title with </script> ends the page's data
  the whole path in the line for Orca:             FAIL: file = <folder>/apex-01.1-built-7eb2926c.html, want the bare name
  the missing folder taken as a fault:             FAIL: without a chat of Orca: exit 1, want 0

`python3 tests/test_card_page.py --pages <folder>` writes the page of each sample of tests/card_samples.json there instead, to look at.
"""
import html.parser
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))

LINE = re.compile(r'::orca-visual\{file="([^"]+)" title="([^"]*)"\}\n\Z')
CHAT = "ORCA_CHAT_SCRATCH_DIR"


def samples():
    with open(os.path.join(helpers.ROOT, "tests", "card_samples.json"), encoding="utf-8") as f:
        return json.load(f)


def write_pages(folder):
    """One page for each sample, with a line that stands for the chat: its colour of text, dark for the two in light."""
    from apex.commands import card
    for name, facts in samples().items():
        colour = "#131414" if name.endswith("-light") else "#f5f6f6"
        helpers.write(folder, name + ".html", card.page(facts) + "<style>:root{--foreground:%s}</style>\n" % colour)


if sys.argv[1:2] == ["--pages"] and len(sys.argv) == 3:
    write_pages(os.path.abspath(sys.argv[2]))
    sys.exit(0)

s = helpers.Suite()
T0 = time.time() - 3600
TITLE = 'The </script><script>alert("x")</script> & <!-- door'


class Data(html.parser.HTMLParser):
    """The text of the page's JSON script, as a browser cuts it: at the first `</script`."""

    def __init__(self):
        super().__init__()
        self.found, self.inside = "", False

    def handle_starttag(self, tag, attrs):
        self.inside = tag == "script" and ("type", "application/json") in attrs

    def handle_endtag(self, tag):
        self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.found += data


def facts_of(path):
    """The facts a page holds, or None when they cannot be read out of it."""
    reader = Data()
    with open(path, encoding="utf-8") as f:
        reader.feed(f.read())
    try:
        return json.loads(reader.found)
    except ValueError:
        return None


os.environ.pop(CHAT, None)  # the chat this test is run from is not the test's
os.environ.update(helpers.GIT_ENV)
os.environ["CLAUDE_CONFIG_DIR"] = helpers.mkdtemp("apex-card-claude-")
repo = helpers.toy_repo()
chat = helpers.mkdtemp("apex-card-chat-")
PHASE = os.path.join(repo, ".apex", "milestones", "v1", "phases", "01-base")
RUNS = os.path.join(repo, ".git", "apex", "runs")


def plan(folder, tasks, subphase=None):
    """`tasks` is [(id, wave, title)]."""
    rows = [dict({"id": i, "part": 1, "type": "feature", "wave": w, "files": [i], "depends_on": [], "tests": [], "size": "small", "ui": True, "title": t},
                 **({"subphase": subphase} if subphase else {})) for i, w, t in tasks]
    head = {"size": {"tag": "small", "parts": 1, "agents": 1}, "criteria": [{"id": "C%d" % n, "text": "t", "measure": "m"} for n in (1, 2)],
            "tasks": rows, "not_built": [], "later": []}
    helpers.write(folder, "plan.md", "---\n%s\n---\n" % json.dumps(head))


def run(name, part, done, at_work=(), state="active", **more):
    """The run file of a part: the units of `done` have ended, those of `at_work` have not."""
    workers = {u: {"unit": u, "worktree": "wt-" + u, "dispatch": "d-" + u, "released": u in done, "line": "done r.json commits=1" if u in done else None,
                   "started": T0, "agent": "claude", "model": "opus", "attempt": 1} for u in list(done) + list(at_work)}
    helpers.write(RUNS, name + "/state.json", json.dumps(dict({"run": name, "part_dir": part, "started": T0, "state": state, "pid": os.getpid(), "args": {},
                                                              "workers": workers}, **more)))


def card(*args, folder=chat, input=None):
    """`apex card` as the lead types it; `folder` is the chat's, None outside Orca."""
    return helpers.apex(repo, "card", *args, env={CHAT: folder} if folder else {}, input=input)


def pages():
    return sorted(os.listdir(chat))


def shown(what, r):
    """The (file, title) of the one line a card prints, or None."""
    m = LINE.match(r.stdout)
    s.ok("%s: exit 0 and only the line for Orca" % what, r.returncode == 0 and bool(m), "exit %d, stdout %r, stderr %r" % (r.returncode, r.stdout, r.stderr[-300:]))
    return m.groups() if m else None


def silent(what, r, needle=""):
    """Exit 0, nothing on stdout and one line on stderr."""
    s.ok("%s: exit %d, want 0" % (what, r.returncode), r.returncode == 0, r.stderr[-300:])
    s.ok("%s = a card, want nothing" % what, r.stdout == "", repr(r.stdout))
    s.ok("%s: one line says why" % what, len(r.stderr.splitlines()) == 1 and needle in r.stderr, repr(r.stderr[-300:]))


def refused(what, r, code, needle=""):
    s.ok("%s: exit %d, want %d" % (what, r.returncode, code), r.returncode == code, r.stderr[-300:])
    s.ok("%s: nothing on stdout" % what, r.stdout == "", repr(r.stdout))
    s.ok("%s: the reason is said" % what, needle in r.stderr and bool(r.stderr.strip()) and "Traceback" not in r.stderr, repr(r.stderr[-300:]))


plan(PHASE, [("P1", 1, TITLE)], subphase="01.1-first")
first = os.path.join(PHASE, "01.1-first")
plan(first, [("T1", 1, "The ground"), ("T2", 1, "The door"), ("T3", 2, "The roof"), ("T4", 3, "The proof")])

# ---- once, and again when a wave is new ------------------------------------------------------------------------------------
run("first-aaa-1", first, ["T1", "T2"], ["T3"])
r = card("waves", first)
got = shown("the first card", r)
s.ok("the waves that need words are said on stderr", "wave 1 needs a name and a sentence" in r.stderr, repr(r.stderr))
if got:
    s.ok("the name of the page: %s" % got[0], bool(re.match(r"apex-01\.1-waves-[0-9a-f]{8}\.html\Z", got[0])))
    s.eq("its title in the line", got[1], "01.1, one of three waves done")
    s.eq("the page is in the folder of the chat", pages(), [got[0]])
silent("a second call with no new wave", card("waves", first), "shown before")
s.eq("pages after the second call", len(pages()), 1)

# ---- the words of the lead -------------------------------------------------------------------------------------------------
words = {"1": {"name": "The floor", "did": "A place for the new code."}}
got = shown("a card with words from stdin", card("waves", first, "--words-file", "-", input=json.dumps(words)))
if got:
    wave = (facts_of(os.path.join(chat, got[0])) or {}).get("waves", [{}])[0]
    s.eq("the words of the lead on their wave", (wave.get("name"), wave.get("said")), ("The floor", "A place for the new code."))
path = helpers.write(helpers.mkdtemp("apex-card-words-"), "words.json", json.dumps({"1": {"name": "The base", "did": "-- it stands."}}))
shown("a card with words from a file", card("waves", first, "--words-file", path))
before = pages()
for what, text in (("no JSON", "the floor"), ("a list", "[]"), ("a wave without a sentence", '{"1": {"name": "x"}}'), ("a name that is no text", '{"1": {"name": 1, "did": "x"}}'),
                   ("a wave that is no number", '{"one": {"name": "x", "did": "y"}}')):
    refused("words that are %s" % what, card("waves", first, "--words-file", "-", input=text), 2, "words")
refused("a words file that is not there", card("waves", first, "--words-file", path + ".none"), 2, "cannot read")
s.eq("pages after the refused words", pages(), before)

run("first-aaa-1", first, ["T1", "T2", "T3"], ["T4"])
got = shown("a new wave", card("waves", first))
if got:
    s.eq("its title", got[1], "01.1, two of three waves done")

# ---- a title cannot break the page, and the line holds the bare name -------------------------------------------------------
run("first-aaa-1", first, ["T1", "T2", "T3", "T4"], state="done")
got = shown("a built part", card("built", first))
if got:
    s.ok("file = %s, want the bare name" % got[0], os.path.basename(got[0]) == got[0] and "/" not in got[0] and "\\" not in got[0])
    facts = facts_of(os.path.join(chat, os.path.basename(got[0])))
    s.ok("a title with </script> ends the page's data", facts is not None and facts.get("sub") == TITLE, repr(facts and facts.get("sub")))
silent("waves, when all are done", card("waves", first), "every wave")

# ---- without a chat of Orca ------------------------------------------------------------------------------------------------
before = pages()
shutil_gone = os.path.join(chat, "gone")
for folder in (None, shutil_gone, path):
    r = card("look", first, folder=folder)
    silent("without a chat of Orca", r, "no card")
s.eq("no file is made without a chat", (pages(), os.path.exists(shutil_gone)), (before, False))

# ---- a run that stopped, with what only the lead knows ----------------------------------------------------------------------
cut = os.path.join(PHASE, "01.2-cut")
plan(cut, [("T1", 1, "First"), ("T2", 2, "Second")])
run("cut-aaa-1", cut, ["T1"], ["T2"], branch="apex/v1-01-base")  # its branch's lock is free
got = shown("a stop at a usage limit", card("stop", cut, "--limit"))
if got:
    s.eq("its sentence", (facts_of(os.path.join(chat, got[0])) or {}).get("sub"), "Usage limit")

# ---- refused ---------------------------------------------------------------------------------------------------------------
refused("built, on a run that did not end", card("built", cut), 1, "did not end done")
refused("a card that is not there yet, with --pr", card("merge", cut, "--pr", "7"), 1)
refused("an unknown kind", card("done", first), 2, "usage:")
refused("an unknown option", card("built", first, "--loud"), 2, "usage:")
refused("a pull request that is no number", card("merge", first, "--pr", "seven"), 2, "usage:")
refused("no folder", card("built"), 2, "usage:")
refused("a folder that is not there", card("built", first + "-none"), 2, "is not a folder")

# ---- the line and the samples ----------------------------------------------------------------------------------------------
try:
    from apex.commands import card as command
except ImportError as e:
    s.ok("apex.commands.card loads: %s" % e, False)
else:
    os.environ[CHAT] = chat
    line, why = command.show("<p>", "apex-x.html", 'A "quoted"\ntitle')
    del os.environ[CHAT]
    s.eq("the title in the line holds no quote and no break", line, '::orca-visual{file="apex-x.html" title="A quoted title"}')
    out = helpers.mkdtemp("apex-card-pages-")
    write_pages(out)
    s.eq("one page for each sample", sorted(os.listdir(out)), sorted(n + ".html" for n in samples()))
    for name, data in samples().items():
        page = os.path.join(out, name + ".html")
        s.ok("the page of %s holds its facts and is under 512 KB" % name, os.path.isfile(page) and facts_of(page) == data and os.path.getsize(page) < 512 * 1024)

s.done()
