#!/usr/bin/env python3
"""
easy talker runner, version 1.0.

This is the reference implementation and the test harness, not the runner
players use. Players run easy_talker.exe, built from easy_talker.nvgt.
It exists so the language has a second, readable implementation to hold
the NVGT runner against, and so the checks can run without NVGT.
A language change has to land here and in easy_talker.nvgt in the same
commit; tests/check_read.sh compares the two and fails when they differ.

easy talker is a very easy scripting language for audio games.
Every line is a plain English sentence. One line does one thing.
Groups of lines end with the word "done". No brackets, no semicolons.

Usage:
    python easy_talker.py program.talk        run a program
    python easy_talker.py --check program.talk   find mistakes without running
    python easy_talker.py --read program.talk    read the program back in plain words

Everything is written to standard output, so a screen reader speaks it.
Needs only Python 3.8 or newer. Nothing else to install.
Sound uses whatever free player is already on the computer; if there is
none, the program still runs and says so once.
"""

import difflib
import getpass
import os
import queue
import random
import shutil
import socket
import subprocess
import sys
import threading
import time

VERSION = "0.3"


# ---------------------------------------------------------------
# Mistakes, spoken in sentences
# ---------------------------------------------------------------

class TalkError(Exception):
    """A mistake in an easy talker program, worded for a person."""

    def __init__(self, line_no, message):
        self.line_no = line_no
        self.message = message
        super().__init__("Line %s: %s" % (line_no, message))


# ---------------------------------------------------------------
# Tokenising: split one line into words, keeping quotes exact
# ---------------------------------------------------------------

def tokenize(line, line_no):
    """Split a line into (text, was_quoted) tokens.

    Text inside double quotes stays exactly as written.
    A missing closing quote is a spoken mistake.
    """
    tokens = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch.isspace():
            i += 1
            continue
        if ch == '"':
            j = line.find('"', i + 1)
            if j == -1:
                raise TalkError(
                    line_no,
                    "This quote is never closed. "
                    "Add a second \" at the end of your text.")
            tokens.append((line[i + 1:j], True))
            i = j + 1
            continue
        # a plain word runs until the next space or quote
        j = i
        while j < n and not line[j].isspace() and line[j] != '"':
            j += 1
        tokens.append((line[i:j], False))
        i = j
    return tokens


def words(tokens):
    """Just the lowercased word texts (quotes lose their flag)."""
    return [(t if q else t.lower()) for t, q in tokens], [q for _, q in tokens]


# ---------------------------------------------------------------
# Parsing: lines become a tree of commands
# ---------------------------------------------------------------

# Every word that can start a line, with one example each, for --words.
WORDS_HELP = [
    ("say", 'say "Hello"'),
    ("set", "set score to 0"),
    ("add", "add 5 to score"),
    ("take", "take 1 from lives"),
    ("ask", 'ask "Your name?" and keep the answer as name'),
    ("ask yes or no", 'ask yes or no "Play again?" and keep the answer as again'),
    ("ask for a password", 'ask for a password "Choose one" and keep the answer as pass'),
    ("ask for a number", 'ask for a number "How many?" and keep the answer as count'),
    ("choose", 'choose from a menu "Main menu" with "Play", "Quit" and keep the choice as pick'),
    ("if", "if score is more than 10"),
    ("otherwise", "otherwise"),
    ("repeat", "repeat 3 times"),
    ("for", "for each pet in pets"),
    ("keep", "keep going"),
    ("stop", "stop"),
    ("skip", "skip"),
    ("to", "to greet"),
    ("give", "give back 42"),
    ("include", 'include "helpers.talk"'),
    ("use", 'use folder "sounds"'),
    ("play", 'play sound "bell.wav"'),
    ("make", "make wind quieter"),
    ("put", 'put "hello" into greeting'),
    ("draw", "draw a rectangle from 10, 10 to 100, 60 in red"),
    ("clear", "clear the screen to blue"),
    ("wait", "wait 2 seconds"),
    ("when", "when the key a is pressed"),
    ("pick", "pick a random number from 1 to 6"),
    ("save", 'save score to "score.txt"'),
    ("load", 'load score from "score.txt"'),
    ("note", "note anything you like, the game skips this line"),
    ("done", "done"),
]

# Every word that can start a line, for "did you mean" help.
START_WORDS = [
    "say", "set", "add", "take", "ask", "choose", "if", "otherwise",
    "repeat", "for", "keep", "stop", "skip", "to", "give", "include",
    "use", "play", "make", "put", "wait", "when", "pick", "save",
    "load", "draw", "clear", "note", "done",
]

# Words that are planned but not built yet, so we can say so kindly.
PLANNED = {
}


class Program:
    def __init__(self):
        self.body = []          # top level commands
        self.commands = {}      # taught commands: first word -> definition
        self.handlers = []      # when the key ... blocks


class Def:
    def __init__(self, line_no, pattern):
        self.line_no = line_no
        self.pattern = pattern      # list of words after "to"
        self.name = pattern[0] if pattern else ""
        self.body = []


class WhenKey:
    def __init__(self, line_no, key):
        self.line_no = line_no
        self.key = key
        self.what = "key"
        self.body = []


class Cmd:
    """One command: a kind plus whatever it needs."""
    def __init__(self, kind, line_no, **kw):
        self.kind = kind
        self.line_no = line_no
        self.__dict__.update(kw)


class GiveBack(Exception):
    def __init__(self, value):
        self.value = value


class StopLoop(Exception):
    pass


class SkipLoop(Exception):
    pass


CMP_PHRASES = [
    ["is", "more", "than"], ["is", "less", "than"],
    ["is", "at", "least"], ["is", "at", "most"],
    ["is", "not"], ["is"], ["equals"], ["="],
    [">"], ["<"], ["=="],
]

MATH_WORDS = {
    "plus": "+", "add": "+", "+": "+",
    "minus": "-", "-": "-",
    "times": "*", "multiplied": "*", "*": "*",
    "divided": "/", "/": "/",
}


COLOURS = {
    "black": (0, 0, 0), "white": (255, 255, 255), "grey": (128, 128, 128),
    "gray": (128, 128, 128), "red": (255, 0, 0), "green": (0, 180, 0),
    "blue": (0, 0, 255), "yellow": (255, 255, 0), "orange": (255, 140, 0),
    "purple": (160, 0, 200), "pink": (255, 105, 180), "brown": (139, 69, 19),
}

COLOUR_HELP = ("The colours are black, white, grey, red, green, blue, "
               "yellow, orange, purple, pink and brown.")


def colour_of(word, line_no):
    """A colour name from the picture sentences, or a friendly mistake."""
    c = COLOURS.get(word.lower())
    if c is None:
        close = difflib.get_close_matches(word.lower(), list(COLOURS), n=1)
        hint = " Did you mean '%s'?" % close[0] if close else ""
        raise TalkError(line_no, "I do not know the colour '%s'.%s %s"
                        % (word, hint, COLOUR_HELP))
    return c


def word_at(toks, word, start=1):
    """Where a word sits, ignoring quoted text: the player's own words in
    quotes must never be read as a keyword."""
    for i in range(start, len(toks)):
        t, q = toks[i]
        if not q and t.lower() == word:
            return i
    return -1


def number_pieces(toks):
    """'10, 10' arrives as one token or as '10,' and '10'. Both mean two
    numbers."""
    pieces = []
    for t, q in toks:
        if q:
            continue
        for part in t.split(","):
            part = part.strip()
            if part:
                pieces.append(part)
    return pieces


def piece_expr(piece):
    body = piece.lstrip("-").replace(".", "", 1)
    if body.isdigit():
        return ("num", float(piece))
    return ("name", piece.lower())


def find_phrase(ws, phrases, start=0):
    """Index of the first phrase occurrence in ws, or -1."""
    for ph in phrases:
        m = len(ph)
        for i in range(start, len(ws) - m + 1):
            if ws[i:i + m] == ph:
                return i
    return -1


class Parser:
    def __init__(self, base_dir="."):
        self.program = Program()
        self.errors = []
        self.base_dir = base_dir
        self.included = set()

    def parse_file(self, path):
        full = os.path.abspath(path)
        if full in self.included:
            return  # including the same file twice is ignored, no loops
        self.included.add(full)
        if not os.path.isfile(full):
            self.errors.append(
                "Line 0: I can't find %s. Check the folder and the name."
                % path)
            return
        old_base = self.base_dir
        self.base_dir = os.path.dirname(full)
        with open(full, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.parse_lines(lines, self.program.body, 0, len(lines),
                         source=os.path.basename(full))
        self.base_dir = old_base

    def parse_lines(self, lines, body, lo, hi, source):
        """Parse lines[lo:hi] into body. Blocks recurse."""
        i = lo
        while i < hi:
            raw = lines[i]
            line_no = i + 1
            text = raw.strip()
            i += 1
            if not text:
                continue
            try:
                toks = tokenize(text, line_no)
            except TalkError as e:
                self.errors.append(str(e))
                continue
            ws, quoted = words(toks)
            first = ws[0] if ws else ""
            if first == "note":
                continue
            if first == "include":
                if len(toks) < 2 or not quoted[1]:
                    self.errors.append(
                        "Line %s: include needs a file name in quotes, "
                        'like include "menus.talk".' % line_no)
                    continue
                inc = toks[1][0]
                inc_path = inc if os.path.isabs(inc) else os.path.join(
                    self.base_dir, inc)
                if not os.path.isfile(inc_path):
                    self.errors.append(
                        "Line %s: I can't find %s. "
                        "Check the folder and the name." % (line_no, inc))
                    continue
                self.parse_file(inc_path)
                continue
            try:
                node, i = self.parse_one(lines, lo, hi, i - 1, ws, quoted,
                                         toks, source)
                if node is not None:
                    body.append(node)
            except TalkError as e:
                if e.line_no == 0:
                    e = TalkError(line_no, e.message)
                self.errors.append(str(e))

    def parse_block(self, lines, lo, hi, start, source):
        """Parse until 'done' or 'otherwise'.

        Returns (body, terminator_index): the index of the done/otherwise
        line itself, so an if can look at what ended its group.
        """
        body = []
        i = start
        while i < hi:
            raw = lines[i]
            line_no = i + 1
            text = raw.strip()
            if not text:
                i += 1
                continue
            try:
                toks = tokenize(text, line_no)
            except TalkError as e:
                self.errors.append(str(e))
                i += 1
                continue
            ws, quoted = words(toks)
            first = ws[0] if ws else ""
            if first in ("done", "otherwise"):
                return body, i
            if first == "note":
                i += 1
                continue
            i += 1
            try:
                node, i = self.parse_one(lines, lo, hi, i - 1, ws, quoted,
                                         toks, source)
                if node is not None:
                    body.append(node)
            except TalkError as e:
                if e.line_no == 0:
                    e = TalkError(line_no, e.message)
                self.errors.append(str(e))
        raise TalkError(hi, "A group starting here never ends. "
                            "Every group needs the word done on its own line.")

    def parse_one(self, lines, lo, hi, idx, ws, quoted, toks, source):
        """Parse one command (and its block) starting at line idx.

        Returns (node, next_line_index). node may be None.
        """
        line_no = idx + 1
        first = ws[0] if ws else ""

        if first in PLANNED:
            raise TalkError(line_no, "I know the word '%s', but %s"
                            % (first, PLANNED[first]))

        if first == "join":
            wi, _ = words(toks)
            if len(wi) < 8 or wi[1:3] != ["server", "ip"]:
                raise TalkError(line_no, "join looks like: join server ip "
                                "\"example.com\" port 5000 as player name.")
            try:
                port_i = wi.index("port", 3)
            except ValueError:
                raise TalkError(line_no, "join needs the word port, like: "
                                "join server ip \"example.com\" port 5000 "
                                "as player name.")
            try:
                as_i = wi.index("as", port_i + 1)
            except ValueError:
                raise TalkError(line_no, "join needs the word as, then your "
                                "player name, like: join server ip "
                                "\"example.com\" port 5000 as player name.")
            host = self.parse_joined(toks[3:port_i])
            port = self.parse_joined(toks[port_i + 1:as_i])
            name = self.parse_joined(toks[as_i + 1:])
            return Cmd("joinserver", line_no, host=host, port=port,
                       player=name), idx + 1

        if first == "start":
            wi, _ = words(toks)
            if len(wi) < 8 or wi[1:4] != ["a", "server", "named"]:
                raise TalkError(line_no, "start looks like: start a server "
                                "named \"my game\" on port 5000.")
            try:
                on_i = wi.index("on", 4)
            except ValueError:
                on_i = -1
            if on_i == -1 or len(wi) <= on_i + 1 or wi[on_i + 1] != "port":
                raise TalkError(line_no, "start needs the words on port, "
                                "like: start a server named \"my game\" "
                                "on port 5000.")
            name = self.parse_joined(toks[4:on_i])
            port = self.parse_joined(toks[on_i + 2:])
            return Cmd("startserver", line_no, sname=name,
                       port=port), idx + 1

        if first == "tell":
            wi, _ = words(toks)
            if len(wi) > 3 and wi[1:3] == ["the", "room"]:
                expr = self.parse_joined(toks[3:])
            elif len(wi) > 2 and wi[1] == "everyone":
                expr = self.parse_joined(toks[2:])
            else:
                raise TalkError(line_no, "tell looks like: tell the room "
                                "\"hello\", or tell everyone \"hello\".")
            return Cmd("tell", line_no, expr=expr), idx + 1

        if first == "say":
            body = toks[1:]
            quiet = False
            bw, bq = words(body)
            if (len(bw) >= 2 and bw[-2:] == ["without", "interrupting"]
                    and not any(bq[-2:])):
                body, quiet = body[:-2], True
            return Cmd("say", line_no, exprs=self.parse_joined(body),
                       quiet=quiet), idx + 1

        if first == "clear":
            wi, _ = words(toks)
            if len(wi) < 5 or wi[1:4] != ["the", "screen", "to"]:
                raise TalkError(line_no, "clear looks like: clear the screen "
                                "to blue.")
            colour_of(wi[4], line_no)
            return Cmd("clear", line_no, colour=wi[4].lower()), idx + 1

        if first == "draw":
            return self.parse_draw(toks, line_no), idx + 1

        if first == "set":
            # set <name ...> to <expr>
            wi, _ = words(toks)
            try:
                to_i = wi.index("to", 1)
            except ValueError:
                raise TalkError(line_no, "set needs the word to, like: "
                                         "set score to 0.")
            shared = wi[1:2] == ["shared"] and to_i > 2
            name = " ".join(wi[2:to_i]) if shared else " ".join(wi[1:to_i])
            if not name:
                raise TalkError(line_no, "set needs a name before to, "
                                         "like: set score to 0.")
            rest = toks[to_i + 1:]
            if not rest:
                raise TalkError(line_no, "set needs a value after to, "
                                         "like: set score to 0.")
            kind = "setshared" if shared else "set"
            # set pets to a list of "cat", "dog"
            rw = [t.lower() if not q else t for t, q in rest]
            if rw[:3] == ["a", "list", "of"]:
                items = self.split_items(rest[3:])
                return Cmd(kind, line_no, name=name,
                           expr=("list", items)), idx + 1
            if rw[:2] == ["a", "random"]:
                return Cmd(kind, line_no, name=name,
                           expr=self.parse_random(rest, line_no)), idx + 1
            return Cmd(kind, line_no, name=name,
                       expr=self.parse_joined(rest)), idx + 1

        if first in ("add", "take"):
            # add 10 to score / take 5 from score
            wi, _ = words(toks)
            link = "to" if first == "add" else "from"
            # adding to a list: add "fish" to pets (same shape)
            try:
                li = wi.index(link, 1)
            except ValueError:
                raise TalkError(line_no, "%s needs the word %s, like: "
                                         "%s 10 %s score."
                                % (first, link, first, link))
            expr = self.parse_joined(toks[1:li])
            name = " ".join(wi[li + 1:])
            if not name:
                raise TalkError(line_no, "%s needs a name after %s."
                                % (first, link))
            return Cmd(first, line_no, name=name, expr=expr), idx + 1

        if first == "ask":
            # ask yes or no "Play again?" and keep the answer as again
            wi, _ = words(toks)
            rest = toks[1:]
            yesno = False
            secret = False
            twice = False
            number = False
            if [w.lower() for w, _ in rest[:3]] == ["yes", "or", "no"]:
                yesno = True
                rest = rest[3:]
            elif [w.lower() for w, _ in rest[:3]] == ["for", "a", "password"]:
                # ask for a password "Choose a password" and keep the
                # answer as pass
                secret = True
                rest = rest[3:]
                if rest and not rest[0][1] and rest[0][0].lower() == "twice":
                    twice = True
                    rest = rest[1:]
            elif [w.lower() for w, _ in rest[:3]] == ["for", "a", "number"]:
                # ask for a number "How many players?" and keep the answer
                # as players
                number = True
                rest = rest[3:]
            if not rest or not rest[0][1]:
                raise TalkError(line_no, 'ask needs a question in quotes, '
                                         'like: ask "Ready?" and keep the '
                                         'answer as reply.')
            prompt = rest[0][0]
            tail = [w.lower() for w, _ in rest[1:]]
            name = self.parse_keep(tail, line_no, "ask")
            return Cmd("ask", line_no, prompt=prompt, yesno=yesno,
                       secret=secret, twice=twice, number=number,
                       name=name), idx + 1

        if first == "choose":
            # choose from a menu "Main menu" with "Play", "Options" and keep
            # the choice as pick
            wi, _ = words(toks)
            if wi[1:3] != ["from", "a"] or len(wi) < 4 or wi[3] != "menu":
                raise TalkError(line_no, 'choose looks like this: choose from '
                                         'a menu "Main menu" with "Play", '
                                         '"Quit" and keep the choice as pick.')
            rest = toks[4:]
            if not rest or not rest[0][1]:
                raise TalkError(line_no, "the menu name needs quotes, like "
                                         '"Main menu".')
            title = rest[0][0]
            rw = [w.lower() for w, _ in rest]
            try:
                with_i = rw.index("with")
            except ValueError:
                raise TalkError(line_no, 'the menu needs the word with, '
                                         'then its items in quotes.')
            tail = rw[with_i + 1:]
            keep_i = find_phrase(tail, [["and", "keep"]])
            if keep_i == -1:
                raise TalkError(line_no, 'the menu needs: and keep the '
                                         'choice as a name.')
            items = self.split_items(rest[with_i + 1:][:keep_i])
            name = self.parse_keep(tail[keep_i:], line_no, "choose")
            return Cmd("menu", line_no, title=title, items=items,
                       name=name), idx + 1

        if first == "if":
            cond = self.parse_condition(toks[1:], line_no)
            body, i = self.parse_block(lines, lo, hi, idx + 1, source)
            node = Cmd("if", line_no, branches=[(cond, body)], other=[])
            # i sits on the line that ended the group: done or otherwise
            while True:
                atoks = tokenize(lines[i].strip(), i + 1)
                aws, _ = words(atoks)
                if aws[0] == "done":
                    return node, i + 1
                if aws[1:2] == ["if"]:
                    c = self.parse_condition(atoks[2:], i + 1)
                    b, i = self.parse_block(lines, lo, hi, i + 1, source)
                    node.branches.append((c, b))
                    continue
                b, i = self.parse_block(lines, lo, hi, i + 1, source)
                node.other = b
                atoks = tokenize(lines[i].strip(), i + 1)
                aws, _ = words(atoks)
                if aws[0] != "done":
                    raise TalkError(i + 1, "an if group can only have one "
                                    "plain otherwise, and it comes last.")
                return node, i + 1

        if first == "otherwise" or first == "done":
            raise TalkError(line_no, "'%s' without a group above it. "
                                     "It belongs under an if or a loop."
                            % first)

        if first == "repeat":
            wi, _ = words(toks)
            if wi[-1:] != ["times"]:
                raise TalkError(line_no, "repeat looks like: repeat 3 times.")
            expr = self.parse_expr(toks[1:-1])
            body, i = self.parse_block(lines, lo, hi, idx + 1, source)
            self.check_done(lines, i, "repeat")
            return Cmd("repeat", line_no, expr=expr, body=body), i + 1

        if first == "for":
            wi, _ = words(toks)
            if wi[1:2] != ["each"]:
                raise TalkError(line_no, "for looks like: for each pet in pets.")
            try:
                in_i = wi.index("in", 2)
            except ValueError:
                raise TalkError(line_no, "for needs the word in, like: "
                                         "for each pet in pets.")
            item = " ".join(wi[2:in_i])
            lst = " ".join(wi[in_i + 1:])
            body, i = self.parse_block(lines, lo, hi, idx + 1, source)
            self.check_done(lines, i, "for each")
            return Cmd("for", line_no, item=item, listname=lst,
                       body=body), i + 1

        if first == "keep":
            wi, _ = words(toks)
            if wi[1:2] == ["shared"]:
                try:
                    at_i = wi.index("at", 2)
                except ValueError:
                    at_i = -1
                if at_i <= 2:
                    raise TalkError(line_no, "keep shared looks like: "
                                             "keep shared score at 0.")
                name = " ".join(wi[2:at_i])
                expr = self.parse_joined(toks[at_i + 1:])
                return Cmd("keepshared", line_no, name=name,
                           expr=expr), idx + 1
            if wi[1:2] == ["going"] and wi[2:3] == ["while"]:
                cond = self.parse_condition(toks[3:], line_no)
            elif wi[1:2] == ["going"]:
                cond = None
            else:
                raise TalkError(line_no, "keep looks like: keep going, or "
                                         "keep going while health is more "
                                         "than 0.")
            body, i = self.parse_block(lines, lo, hi, idx + 1, source)
            self.check_done(lines, i, "keep going")
            return Cmd("keep", line_no, cond=cond, body=body), i + 1

        if first == "stop":
            wi, _ = words(toks)
            if len(wi) == 1:
                return Cmd("stop", line_no), idx + 1
            if wi == ["stop", "every", "sound"]:
                return Cmd("stopallsound", line_no), idx + 1
            # stop <sound name>
            return Cmd("stopsound", line_no,
                       name=" ".join(wi[1:])), idx + 1

        if first == "skip":
            return Cmd("skip", line_no), idx + 1

        if first == "to":
            pattern = [w.lower() for w, _ in toks[1:]]
            if not pattern:
                raise TalkError(line_no, "to needs a name, like: "
                                         "to greet someone.")
            body, i = self.parse_block(lines, lo, hi, idx + 1, source)
            d = Def(line_no, pattern)
            d.body = body
            self.check_done(lines, i, "to " + pattern[0])
            self.program.commands[pattern[0]] = d
            return None, i + 1

        if first == "give":
            wi, _ = words(toks)
            if wi[1:2] != ["back"]:
                raise TalkError(line_no, "give looks like: give back 42.")
            return Cmd("give", line_no,
                       expr=self.parse_joined(toks[2:])), idx + 1

        if first == "use":
            wi, _ = words(toks)
            if wi[1:2] != ["folder"] or len(toks) < 3 or not quoted[2]:
                raise TalkError(line_no, 'use looks like: '
                                         'use folder "sounds".')
            return Cmd("usefolder", line_no, folder=toks[2][0]), idx + 1

        if first == "put":
            wi, _ = words(toks)
            for tail, pan in ((["on", "the", "left"], -1),
                              (["on", "the", "right"], 1),
                              (["in", "the", "middle"], 0)):
                if len(wi) > len(tail) + 1 and wi[-len(tail):] == tail:
                    return Cmd("soundpan", line_no,
                               name=" ".join(wi[1:-len(tail)]),
                               pan=pan), idx + 1
            raise TalkError(line_no, "put looks like: put wind on the "
                                     "left, on the right, or in the "
                                     "middle.")

        if first == "make":
            wi, _ = words(toks)
            if len(wi) > 2 and wi[-1] in ("quieter", "louder"):
                return Cmd("soundvol", line_no,
                           name=" ".join(wi[1:-1]),
                           delta=(-20 if wi[-1] == "quieter" else 20),
                           ), idx + 1
            if len(wi) > 3 and wi[-2] == "pitch" and \
                    wi[-1] in ("higher", "lower"):
                return Cmd("soundpitch", line_no,
                           name=" ".join(wi[1:-2]),
                           delta=(1 if wi[-1] == "higher" else -1),
                           ), idx + 1
            raise TalkError(line_no, "make looks like: make wind quieter, "
                                     "make wind louder, make wind pitch "
                                     "higher, make wind pitch lower.")

        if first == "play":
            wi, _ = words(toks)
            if wi[1:2] != ["sound"] or len(toks) < 3:
                raise TalkError(line_no, 'play looks like: '
                                         'play sound "step.wav".')
            name = None
            repeat = False
            pan = 0
            rw = [w.lower() for w, _ in toks]
            hi = len(rw)
            if rw[hi - 3:hi] == ["on", "the", "left"]:
                pan, hi = -1, hi - 3
            elif rw[hi - 3:hi] == ["on", "the", "right"]:
                pan, hi = 1, hi - 3
            elif rw[hi - 3:hi] == ["in", "the", "middle"]:
                hi -= 3
            volume = None
            pitch = None
            for j in range(hi - 1, 4, -1):
                if rw[j - 1:j + 1] == ["with", "volume"]:
                    volume = self.parse_joined(toks[j + 1:hi])
                    hi = j - 1
                    break
                if rw[j - 1:j + 1] == ["with", "pitch"]:
                    pitch = self.parse_joined(toks[j + 1:hi])
                    hi = j - 1
                    break
            if volume is None or pitch is None:
                for j in range(hi - 1, 4, -1):
                    if volume is None and rw[j - 1:j + 1] == ["with", "volume"]:
                        volume = self.parse_joined(toks[j + 1:hi])
                        hi = j - 1
                        break
                    if pitch is None and rw[j - 1:j + 1] == ["with", "pitch"]:
                        pitch = self.parse_joined(toks[j + 1:hi])
                        hi = j - 1
                        break
            rep_i = -1
            for j in range(3, hi - 1):
                if rw[j:j + 2] == ["on", "repeat"]:
                    rep_i = j
                    break
            if rep_i != -1:
                repeat = True
                if rw[rep_i + 2:rep_i + 3] == ["as"]:
                    if rep_i + 3 >= hi:
                        raise TalkError(line_no, "on repeat as needs a "
                                                 "name after as.")
                    name = " ".join(rw[rep_i + 3:hi])
                hi = rep_i
            if hi <= 2:
                raise TalkError(line_no, 'play needs a sound, like: '
                                         'play sound "step.wav".')
            if quoted[2] and hi == 3:
                fexpr = ("text", toks[2][0])
            else:
                fexpr = self.parse_expr(toks[2:hi])
            return Cmd("play", line_no, file_expr=fexpr, repeat=repeat,
                       name=name, pan=pan, volume=volume,
                       pitch=pitch), idx + 1

        if first == "wait":
            wi, _ = words(toks)
            tail = [w.lower() for w, _ in toks]
            try:
                ak_i = tail.index("key")
                has_any_key = (ak_i >= 3 and tail[ak_i - 2:ak_i + 1]
                               == ["for", "a", "key"])
            except ValueError:
                has_any_key = False
            if has_any_key:
                expr_hi = ak_i - 2
                if expr_hi > 1 and tail[expr_hi - 1] in ("second", "seconds"):
                    expr_hi -= 1
                expr = (self.parse_expr(toks[1:expr_hi]) if expr_hi > 1
                        else None)
                keep_i = find_phrase(tail, [["and", "keep"]], ak_i + 1)
                if keep_i == -1:
                    raise TalkError(line_no, "wait for a key needs: and "
                                             "keep it as a name.")
                name = self.parse_keep(tail[keep_i:], line_no, "wait")
                return Cmd("waitanykey", line_no, expr=expr,
                           name=name), idx + 1
            if wi[1:3] == ["for", "the"] and wi[3:4] == ["key"]:
                key = " ".join(wi[4:])
                if not key:
                    raise TalkError(line_no, "wait for the key needs a key "
                                             "name, like: wait for the key "
                                             "space.")
                key = check_key_name(key, line_no)
                return Cmd("waitkey", line_no, key=key), idx + 1
            unit = wi[-1:] or []
            if unit and unit[0] in ("second", "seconds"):
                expr = self.parse_expr(toks[1:-1])
            elif unit and unit[0] in ("minute", "minutes"):
                expr = ("math", self.parse_expr(toks[1:-1]), "*", ("num", 60))
            else:
                expr = self.parse_expr(toks[1:])
            return Cmd("wait", line_no, expr=expr), idx + 1

        if first == "when":
            wi, _ = words(toks)
            net_what = None
            label = "when the key"
            if wi == ["when", "the", "room", "hears", "a", "message"]:
                net_what, label = "msg", "when the room hears a message"
            elif wi == ["when", "a", "player", "sends", "a", "message"]:
                net_what, label = "msg", "when a player sends a message"
            elif wi == ["when", "a", "player", "joins"]:
                net_what, label = "join", "when a player joins"
            elif wi == ["when", "a", "player", "leaves"]:
                net_what, label = "leave", "when a player leaves"
            if net_what is None:
                if wi[1:3] == ["the", "key"] and wi[-2:] == ["is", "pressed"]:
                    key = " ".join(wi[3:-2])
                else:
                    raise TalkError(line_no, "when looks like: when the key "
                                    "space is pressed. Or: when the room "
                                    "hears a message, when a player joins, "
                                    "when a player leaves, when a player "
                                    "sends a message.")
                if not key:
                    raise TalkError(line_no, "when the key ... is pressed "
                                             "needs a key name, like space.")
                key = check_key_name(key, line_no)
            else:
                key = ""
            body, i = self.parse_block(lines, lo, hi, idx + 1, source)
            h = WhenKey(line_no, key)
            if net_what is not None:
                h.what = net_what
            h.body = body
            self.check_done(lines, i, label)
            self.program.handlers.append(h)
            return None, i + 1

        if first == "pick":
            wi, _ = words(toks)
            tail = [w.lower() for w, _ in toks[1:]]
            keep_i = find_phrase(tail, [["and", "keep"]])
            if wi[1:3] == ["one", "of"]:
                if keep_i == -1:
                    raise TalkError(line_no, "pick needs: and keep it as "
                                             "a name.")
                if keep_i <= 2:
                    raise TalkError(line_no, "pick one of needs a list, "
                                             "like: pick one of pets and "
                                             "keep it as pet.")
                expr = ("randitem", self.parse_expr(toks[3:keep_i + 1]))
                name = self.parse_keep(tail[keep_i:], line_no, "pick")
                return Cmd("set", line_no, name=name, expr=expr), idx + 1
            if wi[1:2] != ["a"] or wi[2:3] != ["random"]:
                raise TalkError(line_no, "pick looks like: pick a random "
                                         "number from 1 to 6 and keep it "
                                         "as dice.")
            expr = self.parse_random(toks[1:], line_no)
            if keep_i == -1:
                raise TalkError(line_no, "pick needs: and keep it as "
                                         "a name.")
            name = self.parse_keep(tail[keep_i:], line_no, "pick")
            return Cmd("set", line_no, name=name, expr=expr), idx + 1

        if first == "save":
            wi, _ = words(toks)
            try:
                to_i = wi.index("to", 1)
            except ValueError:
                raise TalkError(line_no, 'save looks like: '
                                         'save score to "scores.txt".')
            name = " ".join(wi[1:to_i])
            if len(toks) <= to_i + 1 or not quoted[to_i + 1]:
                raise TalkError(line_no, "save needs a file name in quotes.")
            return Cmd("save", line_no, name=name,
                       file=toks[to_i + 1][0]), idx + 1

        if first == "load":
            wi, _ = words(toks)
            try:
                from_i = wi.index("from", 1)
            except ValueError:
                raise TalkError(line_no, 'load looks like: '
                                         'load best score from '
                                         '"scores.txt".')
            name = " ".join(wi[1:from_i])
            if len(toks) <= from_i + 1 or not quoted[from_i + 1]:
                raise TalkError(line_no, "load needs a file name in quotes.")
            return Cmd("load", line_no, name=name,
                       file=toks[from_i + 1][0]), idx + 1

        # maybe a taught command call
        if first in self.program.commands:
            d = self.program.commands[first]
            args, keep = self.match_call(d, toks, line_no)
            return Cmd("call", line_no, defn=d, args=args,
                       keep=keep), idx + 1

        hint = ""
        close = difflib.get_close_matches(first, START_WORDS +
                                          list(self.program.commands), n=1)
        if close:
            hint = " Did you mean '%s'?" % close[0]
        raise TalkError(line_no, "I do not know the word '%s'.%s "
                        "Every line starts with an action word like say, "
                        "set, play, ask, repeat or if." % (first, hint))

    # ----- expression helpers -------------------------------------

    def check_done(self, lines, i, what):
        atoks = tokenize(lines[i].strip(), i + 1)
        aws, _ = words(atoks)
        if aws[0] != "done":
            raise TalkError(i + 1, "'otherwise' only belongs to an if "
                            "group. A %s group ends with done." % what)

    def parse_draw(self, toks, line_no):
        """draw a rectangle / a filled rectangle / a line / a circle / text."""
        # The colour is the last unquoted "in", so text that happens to say
        # "in" inside quotes cannot be mistaken for it.
        in_i = -1
        for i, (t, q) in enumerate(toks):
            if not q and t.lower() == "in":
                in_i = i
        if in_i < 0 or in_i + 1 >= len(toks):
            raise TalkError(line_no, "draw needs a colour at the end, like: "
                            "draw a rectangle from 10, 10 to 100, 60 in red.")
        colour = toks[in_i + 1][0].lower()
        colour_of(colour, line_no)
        wi, _ = words(toks)
        shape = "text"
        start = 1
        if len(wi) >= 4 and wi[1:4] == ["a", "filled", "rectangle"]:
            shape, start = "fill_rect", 4
        elif len(wi) >= 3 and wi[1:3] == ["a", "rectangle"]:
            shape, start = "rect", 3
        elif len(wi) >= 4 and wi[1:4] == ["a", "filled", "circle"]:
            shape, start = "fill_circle", 4
        elif len(wi) >= 3 and wi[1:3] == ["a", "circle"]:
            shape, start = "circle", 3
        elif len(wi) >= 3 and wi[1:3] == ["a", "line"]:
            shape, start = "line", 3
        elif len(wi) >= 2 and wi[1] == "a":
            raise TalkError(line_no, "I do not know what to draw. Try a "
                            "rectangle, a filled rectangle, a line, a circle "
                            "or some text.")

        if shape in ("rect", "fill_rect", "line"):
            example = {
                "rect": "draw a rectangle from 10, 10 to 100, 60 in red.",
                "fill_rect": "draw a filled rectangle from 10, 10 to 100, "
                             "60 in red.",
                "line": "draw a line from 10, 10 to 200, 150 in yellow.",
            }[shape]
            if start >= len(wi) or wi[start] != "from":
                raise TalkError(line_no, "draw %s looks like: %s"
                                % (shape, example))
            to_i = word_at(toks, "to", start + 1)
            if to_i < 0:
                raise TalkError(line_no, "draw %s needs the word to between "
                                "the two corners, like: %s"
                                % (shape, example))
            p1 = number_pieces(toks[start + 1:to_i])
            p2 = number_pieces(toks[to_i + 1:in_i])
            if len(p1) != 2 or len(p2) != 2:
                raise TalkError(line_no, "the corners look like 10, 10 and "
                                "100, 60, with the word to between them. For "
                                "example: %s" % example)
            return Cmd("draw", line_no, shape=shape, colour=colour,
                       exprs=[piece_expr(p) for p in p1 + p2])

        if shape in ("circle", "fill_circle"):
            example = ("draw a circle at 100, 100 with a radius of 40 in "
                       "blue.")
            if start >= len(wi) or wi[start] != "at":
                raise TalkError(line_no, "draw %s looks like: %s"
                                % (shape, example))
            radius_i = word_at(toks, "radius", start + 1)
            if radius_i < 0:
                raise TalkError(line_no, "draw %s needs a radius, like: %s"
                                % (shape, example))
            centre_hi = radius_i
            with_i = word_at(toks, "with", start + 1)
            if 0 <= with_i < radius_i:
                centre_hi = with_i
            centre = number_pieces(toks[start + 1:centre_hi])
            if len(centre) != 2:
                raise TalkError(line_no, "the middle of the circle looks like "
                                "100, 100. For example: %s" % example)
            rad_lo = radius_i + 1
            if rad_lo < in_i and toks[rad_lo][0].lower() == "of":
                rad_lo += 1
            rad = number_pieces(toks[rad_lo:in_i])
            if len(rad) != 1:
                raise TalkError(line_no, "the radius is one number, like: %s"
                                % example)
            return Cmd("draw", line_no, shape=shape, colour=colour,
                       exprs=[piece_expr(p) for p in centre + rad])

        # text
        at_i = word_at(toks, "at", 1)
        if at_i < 0:
            raise TalkError(line_no, "draw text looks like: draw 'Score: ' "
                            "and score at 10, 10 in white.")
        text = self.parse_joined(toks[1:at_i])
        pos = number_pieces(toks[at_i + 1:in_i])
        if len(pos) != 2:
            raise TalkError(line_no, "the position of the text looks like 10, "
                            "10. For example: draw 'Score: ' and score at 10, "
                            "10 in white.")
        return Cmd("draw", line_no, shape="text", colour=colour,
                   exprs=[piece_expr(p) for p in pos], text=text)

    def parse_keep(self, tail, line_no, who):
        """tail begins at 'and keep the answer as name' (or keep it as)."""
        if tail[:2] == ["and", "keep"]:
            tail = tail[2:]
        if tail[:3] == ["the", "answer", "as"]:
            name = " ".join(tail[3:])
        elif tail[:3] == ["the", "choice", "as"]:
            name = " ".join(tail[3:])
        elif tail[:2] == ["it", "as"]:
            name = " ".join(tail[2:])
        else:
            raise TalkError(line_no, "%s needs: and keep the answer as a "
                                     "name." % who)
        if not name:
            raise TalkError(line_no, "keep needs a name after as.")
        return name

    def parse_random(self, toks, line_no):
        """a random number from <expr> to <expr> (stops before 'and keep')."""
        wi, _ = words(toks)
        if wi[:3] != ["a", "random", "number"]:
            raise TalkError(line_no, "random looks like: a random number "
                                     "from 1 to 10.")
        try:
            from_i = wi.index("from", 3)
        except ValueError:
            raise TalkError(line_no, "random needs the word from, like: "
                                     "a random number from 1 to 10.")
        keep_i = find_phrase(wi, [["and", "keep"]])
        end = keep_i if keep_i != -1 else len(wi)
        # find 'to' between from_i+1 and end, not inside quotes
        to_i = -1
        for i in range(from_i + 1, end):
            if wi[i] == "to":
                to_i = i
                break
        if to_i == -1:
            raise TalkError(line_no, "random needs the word to, like: "
                                     "a random number from 1 to 10.")
        lo = self.parse_expr(toks[from_i + 1:to_i])
        hi_e = self.parse_expr(toks[to_i + 1:end])
        return ("random", lo, hi_e)

    def split_items(self, toks):
        """Split comma/and separated quoted items into expressions."""
        parts = []
        current = []
        for t, q in toks:
            text = t if q else t.lower()
            if not q and text in ("and", ","):
                if current:
                    parts.append(current)
                    current = []
                continue
            if text.endswith(","):
                current.append((text[:-1], q))
                parts.append(current)
                current = []
                continue
            current.append((t, q))
        if current:
            parts.append(current)
        return [self.parse_expr(p) for p in parts]

    def parse_joined(self, toks):
        """One or more expressions joined by 'and' or 'with' (text join)."""
        if not toks:
            return ("text", "")
        groups = []
        current = []
        for t, q in toks:
            text = t if q else t.lower()
            if not q and text in ("and", "with"):
                if current:
                    groups.append(current)
                    current = []
                continue
            current.append((t, q))
        if current:
            groups.append(current)
        exprs = [self.parse_expr(g) for g in groups]
        if len(exprs) == 1:
            return exprs[0]
        return ("join", exprs)

    def parse_expr(self, toks):
        """A math expression: terms with plus/minus/times/divided by."""
        toks = [(t, q) for t, q in toks
                if (t if q else t.lower()) not in (",",)]
        if not toks:
            raise TalkError(0, "something is missing here.")
        terms = []
        ops = []
        current = []
        for t, q in toks:
            text = t if q else t.lower()
            if not q and text in MATH_WORDS and text != "add":
                # 'multiplied by' and 'divided by': 'by' is skipped below
                op = MATH_WORDS[text]
                if current:
                    terms.append(current)
                    ops.append(op)
                    current = []
                continue
            if not q and text == "by":
                continue
            current.append((t, q))
        if current:
            terms.append(current)
        parsed = [self.parse_term(g) for g in terms]
        if not parsed:
            raise TalkError(0, "something is missing here.")
        if len(parsed) == 1:
            return parsed[0]
        expr = parsed[0]
        for op, term in zip(ops, parsed[1:]):
            expr = ("math", expr, op, term)
        return expr

    def parse_term(self, toks):
        """One value: quoted text, a number, a random pick, or a name."""
        if len(toks) == 1:
            t, q = toks[0]
            if q:
                return ("text", t)
            low = t.lower()
            try:
                return ("num", int(low))
            except ValueError:
                pass
            try:
                return ("num", float(low))
            except ValueError:
                pass
            return ("name", low)
        wi = [t.lower() if not q else t for t, q in toks]
        if wi[:3] == ["a", "random", "one"]:
            if wi[3:4] != ["of"] or len(toks) < 5:
                raise TalkError(0, "a random one looks like: "
                                   "a random one of pets.")
            return ("randitem", self.parse_expr(toks[4:]))
        if wi[:2] == ["a", "random"]:
            return self.parse_random(toks, 0)
        if wi[:1] == ["item"]:
            try:
                of_i = wi.index("of", 1)
            except ValueError:
                of_i = -1
            if of_i in (-1, 1) or of_i >= len(toks) - 1:
                raise TalkError(0, "item looks like: item 2 of pattern.")
            return ("item", self.parse_expr(toks[1:of_i]),
                    self.parse_expr(toks[of_i + 1:]))
        if wi[:3] == ["the", "count", "of"]:
            if len(toks) <= 3:
                raise TalkError(0, "the count of needs a list, like: "
                                   "the count of pets.")
            return ("count", self.parse_expr(toks[3:]))
        if wi[:2] == ["count", "of"]:
            if len(toks) <= 2:
                raise TalkError(0, "the count of needs a list, like: "
                                   "the count of pets.")
            return ("count", self.parse_expr(toks[2:]))
        return ("name", " ".join(wi))

    def parse_condition(self, toks, line_no):
        wi, _ = words(toks)
        idx = find_phrase(wi, CMP_PHRASES)
        if idx == -1:
            # bare name: true if it holds something
            return ("cond", self.parse_expr(toks), "truthy", None)
        m = len(next(ph for ph in CMP_PHRASES if wi[idx:idx + len(ph)] == ph))
        left = self.parse_expr(toks[:idx])
        right = self.parse_expr(toks[idx + m:])
        op = " ".join(wi[idx:idx + m])
        return ("cond", left, op, right)

    def match_call(self, d, toks, line_no):
        """Match a call line against a taught command's pattern.

        'a name' or 'an name' in the pattern is a parameter. A literal
        pattern word that the caller says differently also becomes a
        parameter, so 'to greet someone' and 'greet "Arvin"' work.
        A trailing 'and keep the answer as X' catches a give back value.
        """
        wi, _ = words(toks)
        keep = None
        keep_i = find_phrase(wi, [["and", "keep"]])
        call_toks = toks
        if keep_i != -1:
            keep = self.parse_keep(wi[keep_i:], line_no, "calling")
            call_toks = toks[:keep_i]
        args = {}
        ci = 1  # call tokens index (0 is the command word)
        pi = 1  # pattern index
        while pi < len(d.pattern):
            pw = d.pattern[pi]
            if pw in ("a", "an") and pi + 1 < len(d.pattern):
                pname = d.pattern[pi + 1]
                if ci >= len(call_toks):
                    raise TalkError(line_no, "'%s' needs a value for %s."
                                    % (d.name, pname))
                args[pname] = self.parse_expr([call_toks[ci]])
                pi += 2
                ci += 1
                continue
            if ci < len(call_toks) and \
               (call_toks[ci][0].lower() if not call_toks[ci][1]
                else call_toks[ci][0]) == pw:
                ci += 1
                pi += 1
                continue
            # pattern word used as a parameter name
            if ci >= len(call_toks):
                raise TalkError(line_no, "'%s' needs a value for %s."
                                % (d.name, pw))
            args[pw] = self.parse_expr([call_toks[ci]])
            pi += 1
            ci += 1
        if ci < len(call_toks):
            extra = " ".join(t for t, _ in call_toks[ci:])
            raise TalkError(line_no, "I did not expect '%s' after %s."
                            % (extra, d.name))
        return args, keep


# ---------------------------------------------------------------
# Running
# ---------------------------------------------------------------

def to_number(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        s = v.strip()
        try:
            return int(s)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            pass
    return None


def to_text(v):
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        r = round(v, 3)
        return str(int(r)) if r == int(r) else str(r)
    if isinstance(v, list):
        return ", ".join(to_text(x) for x in v)
    return str(v)


def truthy(v):
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() not in ("", "no", "false", "0")
    if isinstance(v, list):
        return len(v) > 0
    return bool(v)


class SoundBox:
    """Plays sound files with whatever free player the computer has."""

    def __init__(self):
        self.warned = False
        self.looping = {}   # name -> subprocess.Popen
        self.player = self.find_player()
        self.base_dir = "."
        self.sound_folder = None

    def find_player(self):
        if sys.platform.startswith("win"):
            try:
                import winsound  # noqa
                return "winsound"
            except ImportError:
                pass
        for cand in ("ffplay", "paplay", "aplay", "afplay", "play"):
            if shutil.which(cand):
                return cand
        return None

    def resolve(self, fname):
        cands = []
        if self.sound_folder:
            cands.append(os.path.join(self.sound_folder, fname))
        cands.append(os.path.join(self.base_dir, fname))
        cands.append(fname)
        for c in cands:
            if os.path.isfile(c):
                return c
        return None

    def play(self, fname, repeat=False, name=None, line_no=0):
        path = self.resolve(fname)
        if path is None:
            raise TalkError(line_no, "I can't find %s. Check the folder "
                            "and the name." % fname)
        if self.player is None:
            if not self.warned:
                print("Note: I found no sound player on this computer, so "
                      "play sound lines only pretend. The game still runs.")
                self.warned = True
            return
        if self.player == "winsound":
            import winsound
            flags = winsound.SND_ASYNC | winsound.SND_FILENAME
            if repeat:
                flags |= winsound.SND_LOOP
            try:
                winsound.PlaySound(path, flags)
            except Exception:
                if not self.warned:
                    print("Note: Windows can only play .wav sounds, so %s "
                          "stayed silent." % fname)
                    self.warned = True
            return
        args = {
            "ffplay": ["ffplay", "-nodisp", "-autoexit", "-loglevel",
                       "quiet", path],
            "paplay": ["paplay", path],
            "aplay": ["aplay", "-q", path],
            "afplay": ["afplay", path],
            "play": ["play", "-q", path],
        }[self.player]
        if repeat:
            args = args[:]
            if self.player == "ffplay":
                args[1:1] = ["-loop", "0"]
        try:
            proc = subprocess.Popen(
                args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            if not self.warned:
                print("Note: I could not start the sound player, so %s "
                      "stayed silent." % fname)
                self.warned = True
            return
        if repeat and name:
            self.looping[name] = proc

    def stop(self, name):
        proc = self.looping.pop(name, None)
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
        elif self.player == "winsound":
            import winsound
            winsound.PlaySound(None, 0)

    def stop_all(self):
        for name in list(self.looping):
            self.stop(name)


KEY_WORDS = ("space", "enter", "escape", "tab",
             "up", "down", "left", "right")


def check_key_name(key, line_no):
    """Catch a mistyped key name at parse time, not at play time.
    Returns the name to use ('return' becomes 'enter')."""
    if key == "return":
        return "enter"
    if key in KEY_WORDS or (len(key) == 1 and key.isalnum()):
        return key
    raise TalkError(line_no, "I don't know a key called '%s'. Key names "
                    "are letters, numbers, space, enter, escape, tab, up, "
                    "down, left, right." % key)


class Keys:
    """Reads single keys on Windows (msvcrt) or Linux/Mac (termios)."""

    NAMES = {
        " ": "space", "\r": "enter", "\n": "enter", "\t": "tab",
        "\x1b": "escape",
    }

    def __init__(self):
        self.interactive = sys.stdin.isatty()

    def read_key(self):
        if not self.interactive:
            ch = sys.stdin.read(1)
            return ch
        if sys.platform.startswith("win"):
            import msvcrt
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                ch2 = msvcrt.getwch()
                return {"H": "up", "P": "down", "K": "left",
                        "M": "right"}.get(ch2, "")
            return ch
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                # maybe an arrow key escape sequence
                seq = sys.stdin.read(2)
                return {"[A": "up", "[B": "down", "[C": "right",
                        "[D": "left"}.get(seq, "escape")
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    def read_key_timeout(self, seconds):
        """One key within the time given, or "" when time runs out."""
        deadline = time.monotonic() + seconds
        if not self.interactive:
            ch = sys.stdin.read(1)  # "" at once on end of input
            return ch
        if sys.platform.startswith("win"):
            import msvcrt
            while time.monotonic() < deadline:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        ch2 = msvcrt.getwch()
                        return {"H": "up", "P": "down", "K": "left",
                                "M": "right"}.get(ch2, "")
                    return ch
                time.sleep(0.02)
            return ""
        import select
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    return ""
                ready, _, _ = select.select([fd], [], [], min(left, 0.05))
                if not ready:
                    continue
                ch = sys.stdin.read(1)
                if ch == "\x1b":
                    left = deadline - time.monotonic()
                    ready, _, _ = select.select([fd], [], [],
                                                min(max(left, 0), 0.05))
                    if ready:
                        seq = sys.stdin.read(2)
                        return {"[A": "up", "[B": "down", "[C": "right",
                                "[D": "left"}.get(seq, "escape")
                    return "escape"
                return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    def key_name(self, ch):
        return self.NAMES.get(ch, ch.lower())


class NetBox:
    """Online play for the prototype runner.

    Plain TCP, one text line per message, fields split by tabs.
    The NVGT runner uses ENet instead, so the two runners cannot play
    with each other: Python talks to Python, NVGT talks to NVGT.
    """

    def __init__(self):
        self.active = False
        self.is_server = False
        self.server_name = ""
        self.sock = None
        self.clients = {}        # server side: connection -> player name
        self.shared_names = []
        self.events = queue.Queue()

    def _reader(self, conn):
        buf = b""
        try:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    self.events.put(("packet", conn,
                                     line.decode("utf-8", "replace")))
        except OSError:
            pass
        self.events.put(("disconnect", conn, ""))
        try:
            conn.close()
        except OSError:
            pass

    def _accept_loop(self, srv):
        while True:
            try:
                conn, _addr = srv.accept()
            except OSError:
                return
            threading.Thread(target=self._reader, args=(conn,),
                             daemon=True).start()

    def start_server(self, name, port, line_no):
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("", port))
            srv.listen(16)
        except OSError:
            raise TalkError(line_no, "I could not start the server on that "
                            "port. Maybe another program is using it.")
        self.active = True
        self.is_server = True
        self.server_name = name
        self.sock = srv
        threading.Thread(target=self._accept_loop, args=(srv,),
                         daemon=True).start()

    def join(self, host, port, name, line_no):
        try:
            s = socket.create_connection((host, port), timeout=5)
        except OSError:
            raise TalkError(line_no, "The server can't be reached. Check "
                            "your internet and try again.")
        self.active = True
        self.is_server = False
        self.sock = s
        threading.Thread(target=self._reader, args=(s,), daemon=True).start()
        self.send("join\t" + name)

    def send(self, msg, conn=None):
        target = conn if conn is not None else self.sock
        try:
            target.sendall(msg.encode("utf-8") + b"\n")
        except OSError:
            pass

    def broadcast(self, msg):
        for conn in list(self.clients):
            self.send(msg, conn)


class Drawing:
    """A picture in a window, for anyone watching the screen.

    Optional on purpose: a computer with no tkinter or no screen still runs the
    game, and the picture is skipped with one plain sentence, so drawing can
    never break speech or keys.
    """

    WIDTH = 800
    HEIGHT = 600

    def __init__(self):
        self.root = None
        self.canvas = None
        self.tried = False
        self.ok = False
        self.noted = False

    def start(self):
        if self.tried:
            return self.ok
        self.tried = True
        try:
            import tkinter
            self.root = tkinter.Tk()
            self.root.title("easy talker")
            self.canvas = tkinter.Canvas(self.root, width=self.WIDTH,
                                         height=self.HEIGHT, bg="black",
                                         highlightthickness=0)
            self.canvas.pack()
            self.ok = True
        except Exception:
            self.ok = False
        if not self.ok and not self.noted:
            self.noted = True
            print("Note: this computer has no window to draw in, so the "
                  "picture is skipped. Everything else works.")
        return self.ok

    @staticmethod
    def _hex(rgb):
        return "#%02x%02x%02x" % rgb

    def _pump(self):
        try:
            self.root.update()
        except Exception:
            self.ok = False

    def clear(self, rgb):
        if not self.start():
            return
        self.canvas.delete("all")
        self.canvas.configure(bg=self._hex(rgb))
        self._pump()

    def rect(self, x1, y1, x2, y2, rgb, filled):
        if not self.start():
            return
        x, y = min(x1, x2), min(y1, y2)
        w, h = abs(x2 - x1), abs(y2 - y1)
        self.canvas.create_rectangle(x, y, x + w, y + h,
                                     outline=self._hex(rgb),
                                     fill=self._hex(rgb) if filled else "",
                                     width=1)
        self._pump()

    def line(self, x1, y1, x2, y2, rgb):
        if not self.start():
            return
        self.canvas.create_line(x1, y1, x2, y2, fill=self._hex(rgb), width=1)
        self._pump()

    def circle(self, cx, cy, radius, rgb, filled):
        if not self.start():
            return
        r = max(0, int(radius))
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                outline=self._hex(rgb),
                                fill=self._hex(rgb) if filled else "",
                                width=1)
        self._pump()

    def text(self, shown, x, y, rgb):
        if not self.start():
            return
        self.canvas.create_text(x, y, text=shown, fill=self._hex(rgb),
                                anchor="nw")
        self._pump()


class Runner:
    def __init__(self, program, soundbox=None):
        self.program = program
        self.env = {}
        self.sound = soundbox or SoundBox()
        self.keys = Keys()
        self.net = NetBox()
        self.drawing = Drawing()
        self.depth = 0
        self.started_at = time.monotonic()
        # set while a when-handler runs, so a nested poll_net from the
        # handler's own lines does not eat the next queued message
        self._in_handler = 0

    # ----- online play ---------------------------------------------

    def run_when(self, what):
        for h in self.program.handlers:
            if h.what != what:
                continue
            try:
                self._in_handler += 1
                try:
                    self.run_body(h.body)
                finally:
                    self._in_handler -= 1
            except (StopLoop, TalkError) as e:
                if isinstance(e, TalkError):
                    print(e)

    def have_when(self, what):
        return any(h.what == what for h in self.program.handlers)

    def poll_net(self):
        if not self.net.active or self._in_handler:
            return
        while True:
            try:
                kind, conn, line = self.net.events.get_nowait()
            except queue.Empty:
                return
            if kind == "disconnect":
                if self.net.is_server:
                    name = self.net.clients.pop(conn, None)
                    if name:
                        self.net.broadcast("left\t" + name)
                        self.env["player name"] = name
                        self.run_when("leave")
                else:
                    self.net.active = False
                    print("The connection to the server was lost.")
                continue
            parts = line.split("\t")
            what = parts[0] if parts else ""
            if self.net.is_server:
                if what == "join" and len(parts) >= 2:
                    name = parts[1]
                    self.net.clients[conn] = name
                    self.net.send("welcome\t" + self.net.server_name, conn)
                    for sname in self.net.shared_names:
                        if sname in self.env:
                            self.net.send("set\t%s\t%s"
                                          % (sname, to_text(self.env[sname])),
                                          conn)
                    self.net.broadcast("joined\t" + name)
                    self.env["player name"] = name
                    self.run_when("join")
                elif what == "say" and len(parts) >= 2:
                    name = self.net.clients.get(conn, "someone")
                    self.env["player name"] = name
                    self.env["message"] = parts[1]
                    if self.have_when("msg"):
                        self.run_when("msg")
                    else:
                        self.net.broadcast("msg\t%s\t%s" % (name, parts[1]))
                elif what == "set" and len(parts) >= 3:
                    self.env[parts[1]] = parts[2]
                    self.net.broadcast(line)
            else:
                if what == "welcome" and len(parts) >= 2:
                    print("You are in %s." % parts[1])
                elif what == "joined" and len(parts) >= 2:
                    self.env["player name"] = parts[1]
                    self.run_when("join")
                elif what == "left" and len(parts) >= 2:
                    self.env["player name"] = parts[1]
                    self.run_when("leave")
                elif what == "msg" and len(parts) >= 3:
                    self.env["player name"] = parts[1]
                    self.env["message"] = parts[2]
                    self.run_when("msg")
                elif what == "set" and len(parts) >= 3:
                    self.env[parts[1]] = parts[2]

    def check_port(self, port, line_no):
        if port > 65535:
            raise TalkError(line_no, "That port is too big. Ports are "
                            "between 1 and 65535.")
        if port < 1:
            raise TalkError(line_no, "That port is too small. Ports are "
                            "between 1 and 65535.")
        return int(port)

    # ----- values --------------------------------------------------

    def eval(self, expr, line_no=0):
        kind = expr[0] if isinstance(expr, tuple) else None
        if kind == "text":
            return expr[1]
        if kind == "num":
            return expr[1]
        if kind == "name":
            name = expr[1]
            if name in ("clock", "the clock"):
                return time.monotonic() - self.started_at
            if name not in self.env and name.startswith("the "):
                name = name[4:]
            if name not in self.env:
                raise TalkError(line_no, "I don't know anything called "
                                "'%s'. Set it first, like: set %s to 0."
                                % (expr[1], expr[1]))
            return self.env[name]
        if kind == "join":
            return "".join(to_text(self.eval(e, line_no)) for e in expr[1])
        if kind == "list":
            return [self.eval(e, line_no) for e in expr[1]]
        if kind == "random":
            lo = to_number(self.eval(expr[1], line_no))
            hi = to_number(self.eval(expr[2], line_no))
            if lo is None or hi is None:
                raise TalkError(line_no, "a random number needs two "
                                "numbers, like: a random number from 1 "
                                "to 10.")
            lo, hi = int(lo), int(hi)
            if hi < lo:
                lo, hi = hi, lo
            return random.randint(lo, hi)
        if kind == "randitem":
            v = self.eval(expr[1], line_no)
            if not isinstance(v, list):
                raise TalkError(line_no, "pick one of needs a list, like: "
                                "set pets to a list of \"cat\", \"dog\".")
            if not v:
                raise TalkError(line_no, "I can't pick from an empty list.")
            return random.choice(v)
        if kind == "item":
            iv = to_number(self.eval(expr[1], line_no))
            v = self.eval(expr[2], line_no)
            if not isinstance(v, list):
                raise TalkError(line_no, "item needs a list after of, "
                                "like: item 2 of pattern.")
            if iv is None:
                raise TalkError(line_no, "item needs a number, like: "
                                "item 2 of pattern.")
            i = int(iv)
            if i < 1 or i > len(v):
                raise TalkError(line_no, "There is no item %d in the list; "
                                "it has %d." % (i, len(v)))
            return v[i - 1]
        if kind == "count":
            v = self.eval(expr[1], line_no)
            if not isinstance(v, list):
                raise TalkError(line_no, "the count of needs a list, like: "
                                "the count of pets.")
            return len(v)
        if kind == "math":
            a = to_number(self.eval(expr[1], line_no))
            b = to_number(self.eval(expr[3], line_no))
            if a is None or b is None:
                raise TalkError(line_no, "I can only do math with numbers.")
            op = expr[2]
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                if b == 0:
                    raise TalkError(line_no, "I can't divide by zero. "
                                    "Nothing can be split into zero parts.")
                return a / b
        raise TalkError(line_no, "I could not understand this value.")

    def eval_cond(self, cond, line_no=0):
        _, left, op, right = cond
        lv = self.eval(left, line_no)
        if op == "truthy":
            return truthy(lv)
        rv = self.eval(right, line_no)
        ln, rn = to_number(lv), to_number(rv)
        if ln is not None and rn is not None:
            lv, rv = ln, rn
        else:
            lv, rv = to_text(lv).lower(), to_text(rv).lower()
        if op in ("is", "equals", "=", "=="):
            return lv == rv
        if op == "is not":
            return lv != rv
        if op == "is more than" or op == ">":
            return lv > rv
        if op == "is less than" or op == "<":
            return lv < rv
        if op == "is at least":
            return lv >= rv
        if op == "is at most":
            return lv <= rv
        return False

    # ----- input helpers -------------------------------------------

    def ask(self, prompt, line_no):
        print(to_text(self.eval(prompt, line_no)) if isinstance(prompt, tuple)
              else prompt)
        try:
            answer = input("> ")
        except EOFError:
            answer = ""
        return answer.strip()

    def ask_secret(self, prompt, line_no, twice):
        """Ask with the typing hidden: the answer is not echoed, so nobody
        nearby and no screen reader hears or shows it. With twice, ask a
        second time and keep asking until the two answers match."""
        text = to_text(self.eval(prompt, line_no)) if isinstance(prompt, tuple) \
            else prompt
        first = self.read_hidden(text)
        if not twice:
            return first.strip()
        while True:
            second = self.read_hidden("Type it again.")
            if second.strip() == first.strip():
                return first.strip()
            print("Those two were not the same. Let us try again.")
            first = self.read_hidden(text)

    def read_hidden(self, prompt):
        print(prompt)
        try:
            if sys.stdin is not None and sys.stdin.isatty():
                return getpass.getpass("> ")
            return input("> ")
        except EOFError:
            return ""

    def ask_number(self, prompt, line_no):
        """Ask until the answer is a number, then keep the number."""
        text = to_text(self.eval(prompt, line_no)) if isinstance(prompt, tuple) \
            else prompt
        while True:
            answer = self.ask(text, line_no)
            value = to_number(answer)
            if value is not None:
                return value
            print("I need a number there, like 3. Try again.")

    def menu(self, title, items, line_no):
        labels = [to_text(self.eval(e, line_no)) for e in items]
        if not labels:
            raise TalkError(line_no, "this menu has no items.")
        if not self.keys.interactive:
            print(title)
            for i, label in enumerate(labels, 1):
                print("%d. %s" % (i, label))
            print("Type the number or the words of your choice.")
            try:
                answer = input("> ").strip()
            except EOFError:
                answer = ""
            n = to_number(answer)
            if n is not None and 1 <= int(n) <= len(labels):
                return labels[int(n) - 1]
            for label in labels:
                if label.lower() == answer.lower():
                    return label
            raise TalkError(line_no, "'%s' is not one of the menu choices."
                            % answer)
        # interactive: arrow keys speak each item
        print(title)
        print("Use the up and down arrows. Enter chooses. "
              "You hear the item under your finger.")
        pos = 0
        print(labels[0])
        while True:
            key = self.keys.key_name(self.keys.read_key())
            if key == "up":
                pos = (pos - 1) % len(labels)
                print(labels[pos])
            elif key == "down":
                pos = (pos + 1) % len(labels)
                print(labels[pos])
            elif key == "enter":
                print(labels[pos])
                return labels[pos]

    # ----- running ---------------------------------------------------

    def run_body(self, body):
        for node in body:
            self.poll_net()
            self.run_one(node)

    def run_one(self, node):
        k = node.kind
        ln = node.line_no
        if k == "say":
            print(to_text(self.eval(node.exprs, ln)))
        elif k == "set":
            self.env[node.name] = self.eval(node.expr, ln)
        elif k == "add":
            value = self.eval(node.expr, ln)
            current = self.env.get(node.name)
            if isinstance(current, list):
                current.append(value)
            else:
                n_new, n_old = to_number(value), to_number(current)
                if n_new is not None and n_old is not None:
                    self.env[node.name] = n_old + n_new
                elif current is None:
                    raise TalkError(ln, "I don't know anything called "
                                    "'%s'. Set it first." % node.name)
                else:
                    self.env[node.name] = to_text(current) + to_text(value)
        elif k == "take":
            value = to_number(self.eval(node.expr, ln))
            current = to_number(self.env.get(node.name))
            if value is None or current is None:
                raise TalkError(ln, "take works on numbers, like: "
                                "take 5 from score.")
            self.env[node.name] = current - value
        elif k == "ask":
            if getattr(node, "secret", False):
                answer = self.ask_secret(("text", node.prompt), ln,
                                         getattr(node, "twice", False))
            elif getattr(node, "number", False):
                answer = self.ask_number(("text", node.prompt), ln)
            else:
                answer = self.ask(("text", node.prompt), ln)
            if getattr(node, "number", False):
                self.env[node.name] = to_number(answer)
            elif node.yesno:
                first = answer.strip().lower()[:1]
                self.env[node.name] = "yes" if first == "y" else "no"
            else:
                self.env[node.name] = answer
        elif k == "menu":
            self.env[node.name] = self.menu(node.title, node.items, ln)
        elif k == "if":
            for cond, body in node.branches:
                if self.eval_cond(cond, ln):
                    self.run_body(body)
                    break
            else:
                self.run_body(node.other)
        elif k == "repeat":
            times = to_number(self.eval(node.expr, ln))
            if times is None:
                raise TalkError(ln, "repeat needs a number, like: "
                                "repeat 3 times.")
            for _ in range(int(times)):
                try:
                    self.run_body(node.body)
                except SkipLoop:
                    continue
                except StopLoop:
                    break
        elif k == "for":
            lst = self.env.get(node.listname)
            if not isinstance(lst, list):
                raise TalkError(ln, "'%s' is not a list. Make one first, "
                                'like: set %s to a list of "a", "b".'
                                % (node.listname, node.listname))
            for value in list(lst):
                self.env[node.item] = value
                try:
                    self.run_body(node.body)
                except SkipLoop:
                    continue
                except StopLoop:
                    break
        elif k == "keep":
            guard = 0
            while True:
                if node.cond is not None and not self.eval_cond(node.cond, ln):
                    break
                guard += 1
                if guard > 1000000:
                    raise TalkError(ln, "this loop ran a million rounds, so "
                                    "I stopped it. That usually means it "
                                    "can never finish.")
                try:
                    self.run_body(node.body)
                except SkipLoop:
                    continue
                except StopLoop:
                    break
        elif k == "stop":
            raise StopLoop()
        elif k == "skip":
            raise SkipLoop()
        elif k == "give":
            raise GiveBack(self.eval(node.expr, ln))
        elif k == "call":
            self.call(node, ln)
        elif k == "usefolder":
            self.sound.sound_folder = (
                node.folder if os.path.isabs(node.folder)
                else os.path.join(self.sound.base_dir, node.folder))
        elif k == "play":
            # pan and volume need the NVGT runner; the prototype plays
            # the sound as it is, through the computer's own player
            fname = to_text(self.eval(node.file_expr, ln))
            self.sound.play(fname, repeat=node.repeat, name=node.name,
                            line_no=ln)
        elif k == "stopallsound":
            self.sound.stop_all()
        elif k == "stopsound":
            self.sound.stop(node.name)
        elif k in ("soundpan", "soundvol", "soundpitch"):
            # steering a playing sound is NVGT-only, like volume and
            # pan at play time; the Python runner plays sounds as they are
            pass
        elif k == "clear":
            self.drawing.clear(COLOURS[node.colour])
        elif k == "draw":
            nums = []
            for e in node.exprs:
                v = to_number(self.eval(e, ln))
                if v is None:
                    raise TalkError(ln, "a drawing position has to be a "
                                    "number, like 10, 10.")
                nums.append(int(v))
            rgb = COLOURS[node.colour]
            if node.shape == "text":
                self.drawing.text(to_text(self.eval(node.text, ln)),
                                  nums[0], nums[1], rgb)
            elif node.shape == "circle":
                self.drawing.circle(nums[0], nums[1], nums[2], rgb, False)
            elif node.shape == "fill_circle":
                self.drawing.circle(nums[0], nums[1], nums[2], rgb, True)
            elif node.shape == "line":
                self.drawing.line(nums[0], nums[1], nums[2], nums[3], rgb)
            else:
                self.drawing.rect(nums[0], nums[1], nums[2], nums[3], rgb,
                                  node.shape == "fill_rect")
        elif k == "wait":
            secs = to_number(self.eval(node.expr, ln))
            if secs is None:
                raise TalkError(ln, "wait needs a number, like: "
                                "wait 2 seconds.")
            left = max(0.0, float(secs))
            while left > 0:
                slice_ = min(left, 0.05)
                if self.net.active:
                    self.poll_net()
                time.sleep(slice_)
                left -= slice_
        elif k == "joinserver":
            host = to_text(self.eval(node.host, ln))
            port = to_number(self.eval(node.port, ln))
            if port is None:
                raise TalkError(ln, "the port needs to be a number, "
                                "like 5000.")
            port = self.check_port(port, ln)
            if self.net.active:
                raise TalkError(ln, "you are already connected to a server.")
            name = to_text(self.eval(node.player, ln))
            self.net.join(host, port, name, ln)
        elif k == "startserver":
            name = to_text(self.eval(node.sname, ln))
            port = to_number(self.eval(node.port, ln))
            if port is None:
                raise TalkError(ln, "the port needs to be a number, "
                                "like 5000.")
            port = self.check_port(port, ln)
            if self.net.active:
                raise TalkError(ln, "a server is already running here.")
            self.net.start_server(name, port, ln)
            print("The server %s is running. Press control and c to stop "
                  "it." % name)
        elif k == "tell":
            value = to_text(self.eval(node.expr, ln))
            if not self.net.active:
                raise TalkError(ln, "you are not connected to a server. "
                                "Join one first, or start one.")
            if self.net.is_server:
                self.net.broadcast("msg\t%s\t%s"
                                   % (self.net.server_name, value))
            else:
                self.net.send("say\t" + value)
        elif k == "setshared":
            value = self.eval(node.expr, ln)
            self.env[node.name] = value
            if self.net.active:
                packet = "set\t%s\t%s" % (node.name, to_text(value))
                if self.net.is_server:
                    self.net.broadcast(packet)
                else:
                    self.net.send(packet)
        elif k == "keepshared":
            value = self.eval(node.expr, ln)
            self.env[node.name] = value
            if node.name not in self.net.shared_names:
                self.net.shared_names.append(node.name)
            if self.net.active and self.net.is_server:
                self.net.broadcast("set\t%s\t%s"
                                   % (node.name, to_text(value)))
        elif k == "waitkey":
            print("Press %s to go on." % node.key)
            while True:
                if self.keys.key_name(self.keys.read_key()) == node.key:
                    break
        elif k == "waitanykey":
            timeout = None
            if node.expr is not None:
                timeout = to_number(self.eval(node.expr, ln))
                if timeout is None:
                    raise TalkError(ln, "wait for a key needs a number of "
                                    "seconds, like: wait 2 seconds for a "
                                    "key and keep it as pressed.")
            if timeout is None:
                ch = self.keys.read_key()
                self.env[node.name] = self.keys.key_name(ch)
            else:
                ch = self.keys.read_key_timeout(float(timeout))
                self.env[node.name] = "" if ch == "" else \
                    self.keys.key_name(ch)
        elif k == "save":
            value = self.env.get(node.name)
            if value is None:
                raise TalkError(ln, "I don't know anything called '%s', "
                                "so there is nothing to save." % node.name)
            path = node.file if os.path.isabs(node.file) else \
                os.path.join(self.sound.base_dir, node.file)
            with open(path, "w", encoding="utf-8") as f:
                f.write(to_text(value) + "\n")
        elif k == "load":
            path = node.file if os.path.isabs(node.file) else \
                os.path.join(self.sound.base_dir, node.file)
            if not os.path.isfile(path):
                # first run with no save file yet: start fresh at 0
                print("Note: no saved file called %s yet, so %s starts "
                      "at 0." % (node.file, node.name))
                self.env[node.name] = 0
                return
            with open(path, "r", encoding="utf-8") as f:
                self.env[node.name] = f.read().strip()

    def call(self, node, ln):
        d = node.defn
        if self.depth > 100:
            raise TalkError(ln, "commands are calling each other too "
                            "deeply. That usually means one calls itself "
                            "forever.")
        saved = dict(self.env)
        for pname, pexpr in node.args.items():
            self.env[pname] = self.eval(pexpr, ln)
        self.depth += 1
        result = None
        try:
            self.run_body(d.body)
        except GiveBack as g:
            result = g.value
        finally:
            self.depth -= 1
        # keep new names the command set, drop nothing (simple rules)
        if node.keep:
            self.env[node.keep] = result
        _ = saved

    def run(self):
        self.run_body(self.program.body)
        if self.net.active and self.net.is_server:
            try:
                while True:
                    self.poll_net()
                    time.sleep(0.05)
            except KeyboardInterrupt:
                pass
            return
        any_net = any(h.what != "key" for h in self.program.handlers)
        any_key = any(h.what == "key" for h in self.program.handlers)
        if any_net:
            if any_key:
                print("Note: in this prototype runner, online handlers "
                      "and key handlers do not run at the same time. "
                      "Listening online only. Press control and c to stop.")
            try:
                while True:
                    self.poll_net()
                    if not self.net.active:
                        break
                    time.sleep(0.05)
            except KeyboardInterrupt:
                pass
        elif self.program.handlers:
            self.key_loop()

    def key_loop(self):
        names = ", ".join(h.key for h in self.program.handlers)
        print("Listening for keys: %s. Press escape to stop." % names)
        while True:
            ch = self.keys.read_key()
            name = self.keys.key_name(ch)
            if name == "escape":
                break
            for h in self.program.handlers:
                if h.key == name:
                    try:
                        self.run_body(h.body)
                    except StopLoop:
                        return
                    break
        self.sound.stop_all()


# ---------------------------------------------------------------
# Read aloud mode
# ---------------------------------------------------------------

def describe(body, out, indent=0):
    pad = "  " * indent
    for node in body:
        ln = node.line_no
        k = node.kind
        if k == "say":
            if isinstance(node.exprs, tuple) and node.exprs[0] == "text":
                out.append("%sLine %d: say: %s" % (pad, ln,
                                                   node.exprs[1]))
            else:
                out.append("%sLine %d: say something computed" % (pad, ln))
        elif k == "set":
            out.append("%sLine %d: set %s" % (pad, ln, node.name))
        elif k in ("add", "take"):
            link = "into" if k == "add" else "from"
            out.append("%sLine %d: %s %s %s" % (pad, ln, k, link,
                                                node.name))
        elif k == "ask":
            if getattr(node, "secret", False):
                what = ("ask for a password twice" if getattr(node, "twice", False)
                        else "ask for a password")
            elif getattr(node, "number", False):
                what = "ask for a number"
            elif node.yesno:
                what = "ask yes or no"
            else:
                what = "ask"
            out.append("%sLine %d: %s, keep the answer as %s"
                       % (pad, ln, what, node.name))
        elif k == "menu":
            out.append("%sLine %d: a menu called %s" % (pad, ln, node.title))
        elif k == "if":
            out.append("%sLine %d: a choice starts" % (pad, ln))
            for _, b in node.branches:
                describe(b, out, indent + 1)
            if node.other:
                out.append("%s  otherwise:" % pad)
                describe(node.other, out, indent + 1)
            out.append("%s  end of the choice" % pad)
        elif k in ("repeat", "for", "keep"):
            out.append("%sLine %d: a loop starts" % (pad, ln))
            describe(node.body, out, indent + 1)
            out.append("%s  end of the loop" % pad)
        elif k == "play":
            fe = node.file_expr
            if fe[0] == "text":
                what = "the sound %s" % fe[1]
            elif fe[0] == "name":
                what = "the sound whose name is in %s" % fe[1]
            else:
                what = "a sound"
            out.append("%sLine %d: play %s" % (pad, ln, what))
        elif k == "stop":
            out.append("%sLine %d: stop the loop" % (pad, ln))
        elif k == "skip":
            out.append("%sLine %d: skip to the next round" % (pad, ln))
        elif k == "give":
            out.append("%sLine %d: give back an answer" % (pad, ln))
        elif k == "save":
            out.append("%sLine %d: save %s to the file %s"
                       % (pad, ln, node.name, node.file))
        elif k == "load":
            out.append("%sLine %d: load %s from the file %s"
                       % (pad, ln, node.name, node.file))
        elif k == "usefolder":
            out.append("%sLine %d: use the sounds folder %s"
                       % (pad, ln, node.folder))
        elif k == "stopsound":
            out.append("%sLine %d: stop the sound %s" % (pad, ln, node.name))
        elif k == "stopallsound":
            out.append("%sLine %d: stop every sound" % (pad, ln))
        elif k == "soundpan":
            out.append("%sLine %d: move the sound %s to one side"
                       % (pad, ln, node.name))
        elif k == "soundvol":
            out.append("%sLine %d: make the sound %s quieter or louder"
                       % (pad, ln, node.name))
        elif k == "soundpitch":
            out.append("%sLine %d: change the pitch of the sound %s"
                       % (pad, ln, node.name))
        elif k == "waitkey":
            out.append("%sLine %d: wait for the key %s" % (pad, ln, node.key))
        elif k == "waitanykey":
            out.append("%sLine %d: wait for any key, keep it as %s"
                       % (pad, ln, node.name))
        elif k == "clear":
            out.append("%sLine %d: clear the screen to %s"
                       % (pad, ln, node.colour))
        elif k == "draw":
            out.append("%sLine %d: draw %s in %s"
                       % (pad, ln, node.shape, node.colour))
        elif k == "wait":
            out.append("%sLine %d: wait" % (pad, ln))
        elif k == "call":
            out.append("%sLine %d: do %s" % (pad, ln, node.defn.name))
        elif k == "joinserver":
            out.append("%sLine %d: join a server" % (pad, ln))
        elif k == "startserver":
            out.append("%sLine %d: start a server" % (pad, ln))
        elif k == "tell":
            out.append("%sLine %d: tell the room something" % (pad, ln))
        elif k == "setshared":
            out.append("%sLine %d: set shared %s" % (pad, ln, node.name))
        elif k == "keepshared":
            out.append("%sLine %d: keep shared %s" % (pad, ln, node.name))
        else:
            out.append("%sLine %d: %s" % (pad, ln, k))


# ---------------------------------------------------------------
# Main
# ---------------------------------------------------------------

def library_message(path):
    """A file that only defines commands is a library, not a game.

    Say so in plain words, and name a script that includes it when one sits
    beside it, so a beginner who opens the wrong file is pointed at the right
    one instead of seeing nothing at all.
    """
    here = os.path.dirname(os.path.abspath(path))
    name = os.path.basename(path)
    words = ["This file only defines commands for other scripts to use.",
             "It does nothing on its own."]
    # A library says in a note which script uses it, so the answer travels
    # with the file instead of needing the folder to be searched.
    try:
        own = open(os.path.abspath(path), encoding="utf-8").read().splitlines()
        for line in own:
            if line.strip().lower().startswith("note"):
                for word in line.split():
                    if word.endswith(".talk") and word != name:
                        words.append("Try %s, which uses it."
                                     % word.strip(",.;:"))
                        return " ".join(words)
    except OSError:
        pass
    try:
        for other in sorted(os.listdir(here)):
            if not other.endswith(".talk") or other == name:
                continue
            try:
                text = open(os.path.join(here, other), encoding="utf-8").read()
            except OSError:
                continue
            if ('include "%s"' % name) in text:
                words.append("Try %s, which uses it." % other)
                return " ".join(words)
    except OSError:
        pass
    words.append("Include it from your own game, or run one of the examples.")
    return " ".join(words)


def main(argv):
    args = [a for a in argv[1:]]
    check = "--check" in args
    read_aloud = "--read" in args
    words_mode = "--words" in args
    args = [a for a in args if a not in ("--check", "--read", "--words")]
    if words_mode:
        print("Here is everything you can type, with one example each.")
        for word, example in WORDS_HELP:
            print("%s: %s" % (word, example))
        print("Every line starts with one of these. Groups end with done.")
        return 0
    if not args:
        print(__doc__)
        return 0
    path = args[0]
    if not os.path.isfile(path):
        print("I can't find %s. Check the folder and the name." % path)
        return 1
    parser = Parser(base_dir=os.path.dirname(os.path.abspath(path)))
    parser.parse_file(path)
    if check:
        if parser.errors:
            print("I found %d mistake%s:"
                  % (len(parser.errors), "s" if len(parser.errors) > 1
                     else ""))
            for e in parser.errors:
                print(e)
            return 1
        print("All good. I found no mistakes.")
        return 0
    if parser.errors:
        print("I can't run this yet. Fix these first:")
        for e in parser.errors:
            print(e)
        return 1
    if not read_aloud and not parser.program.body and parser.program.commands:
        print(library_message(path))
        return 0
    if read_aloud:
        out = []
        describe(parser.program.body, out)
        for d in parser.program.commands.values():
            out.append("Your command '%s':" % d.name)
            describe(d.body, out, 1)
        for line in out:
            print(line)
        return 0
    sound = SoundBox()
    sound.base_dir = os.path.dirname(os.path.abspath(path))
    runner = Runner(parser.program, sound)
    try:
        runner.run()
    except TalkError as e:
        print(str(e))
        sound.stop_all()
        return 1
    except KeyboardInterrupt:
        print("Stopped.")
        sound.stop_all()
        return 0
    sound.stop_all()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
