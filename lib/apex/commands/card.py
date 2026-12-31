"""`apex card KIND FOLDER [--words-file PATH|-] [--limit] [--pr N]`: write one card of the chat as a page and print the line that shows it.

The facts are apex.cards', the drawing is templates/card.html's. `page(facts)` knows nothing of the host; `show(page, name, title)` holds all of it: the folder of
the chat (`ORCA_CHAT_SCRATCH_DIR`), whether this card was shown (a page of its name is there), and the line. Exit 0 with the line on stdout, or with nothing there and
one line on stderr when there is no card to show; 1 when the card would not be true; 2 for a usage error.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

from apex import cards, plan_step, sysutil, textopts

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))), "templates", "card.html")


def page(facts):
    """The whole page of a card. `<`, `>` and `&` are escapes in its JSON, so no text of the facts can end the script that holds it."""
    with open(TEMPLATE, encoding="utf-8") as f:
        template = f.read()
    data = json.dumps(facts).replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return template.replace("__FACTS__", data, 1)


def show(page, name, title):
    """(the line that shows `page` in the chat, None), or (None, why nothing is shown)."""
    folder = os.environ.get("ORCA_CHAT_SCRATCH_DIR")
    if not folder:
        return None, "no chat of Orca here (ORCA_CHAT_SCRATCH_DIR is not set): no card"
    path = os.path.join(folder, name)
    if os.path.exists(path):
        return None, "this card was shown before"
    try:
        sysutil.write_private(path, page)
    except OSError as e:
        return None, "the folder of the chat cannot be written (%s): no card" % (e.strerror or e)
    return '::orca-visual{file="%s" title="%s"}' % (name, " ".join(title.replace('"', "").split())), None


def _name(folder, kind, about):
    """`apex-<the part's number, or the phase's slug>-<kind>-<hash of what the card is about>.html`."""
    base = os.path.basename(folder)
    who = re.sub(r"^\d+-", "", base) if os.path.basename(os.path.dirname(folder)) == "phases" else base.split("-", 1)[0]
    return "apex-%s-%s-%s.html" % (re.sub(r"[^\w.-]", "-", who), kind, hashlib.sha256(about.encode("utf-8")).hexdigest()[:8])


def _words(text):
    """The words of the lead, `{"<wave>": {"name": TEXT, "did": TEXT}}`, or None when `text` is not that."""
    try:
        words = json.loads(text)
    except ValueError:
        return None
    ok = isinstance(words, dict) and all(k.isdigit() and isinstance(v, dict) and set(v) == {"name", "did"} and all(isinstance(t, str) and t.strip() for t in v.values())
                                         for k, v in words.items())
    return words if ok else None


def main(argv):
    argv = textopts.expand(argv, ("words",), "apex card", eq=True)
    if argv is None:
        return 2
    p = argparse.ArgumentParser(prog="apex card", allow_abbrev=False)
    p.add_argument("kind", choices=sorted(cards.KINDS))
    p.add_argument("folder")
    p.add_argument("--words", help="the names and sentences of waves; --words-file PATH|- reads them")
    p.add_argument("--limit", action="store_true", help="`stop`: a usage limit cut the run")
    p.add_argument("--pr", type=int, help="`merge` and `merged`: the pull request")
    args = p.parse_args(argv)
    words = None if args.words is None else _words(args.words)
    if args.words is not None and words is None:
        sys.stderr.write('apex card: the words are not {"<wave>": {"name": "...", "did": "..."}}\n')
        return 2
    try:
        folder = plan_step.resolve(args.folder)
    except plan_step.CannotRun as e:
        sys.stderr.write("apex card: %s\n" % e)
        return 2
    try:
        facts, about, missing = cards.card(args.kind, folder, time.time(), words=words, limit=args.limit, pr=args.pr)
    except cards.Nothing as e:
        sys.stderr.write("apex card: %s\n" % e)
        return 0
    except cards.NotTrue as e:
        sys.stderr.write("apex card: %s\n" % e)
        return 1
    line, why = show(page(facts), _name(folder, args.kind, about), facts["title"])
    if line is None:
        sys.stderr.write("apex card: %s\n" % why)
        return 0
    print(line)
    for text in missing:
        sys.stderr.write(text + "\n")
    return 0
