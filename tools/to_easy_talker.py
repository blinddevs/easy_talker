#!/usr/bin/env python3
"""Turn an NVGT/BGT script or a Python script into easy talker, by rule.

Every rule is written down here, and nothing is guessed at. The same input
always gives the same output. Anything without a rule is named in the report
with its line number and a reason, so nothing is dropped in silence.

Usage:
  python3 tools/to_easy_talker.py game.nvgt          writes game.talk
  python3 tools/to_easy_talker.py game.py -o mine.talk
  python3 tools/to_easy_talker.py game.nvgt --report         just the report
  python3 tools/to_easy_talker.py game.nvgt --no-say        no spoken copy

Next to the .talk file it writes <name>.report.talk, a tiny easy talker
program that speaks the report when it is run, so the result can be heard
rather than read.
"""

import os
import re
import sys

# ---------------------------------------------------------------- helpers

SPEAK_CALLS = ("screen_reader_speak", "screen_reader_output", "speak", "alert",
               "println", "print")
KEY_NAMES = {
    "key_space": "space", "key_enter": "enter", "key_return": "enter",
    "key_escape": "escape", "key_tab": "tab", "key_up": "up",
    "key_down": "down", "key_left": "left", "key_right": "right",
}


class Skipped(Exception):
    """A construct with no rule. The message is what the report says."""


def strip_nvgt_comments(text):
    out = []
    in_block = False
    for line in text.splitlines():
        if in_block:
            if "*/" in line:
                in_block = False
                line = line.split("*/", 1)[1]
            else:
                out.append("")
                continue
        while "/*" in line:
            before, rest = line.split("/*", 1)
            if "*/" in rest:
                line = before + rest.split("*/", 1)[1]
            else:
                line = before
                in_block = True
                break
        if "//" in line:
            line = line.split("//", 1)[0]
        out.append(line)
    return out


def split_quoted(text):
    """Split on commas that are not inside quotes."""
    parts, cur, quoted = [], "", False
    for ch in text:
        if ch == '"':
            quoted = not quoted
            cur += ch
        elif ch == "," and not quoted:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip() != ""]


def talk_text(expr):
    """An NVGT/Python expression as easy talker words."""
    e = expr.strip().rstrip(";").strip()
    e = re.sub(r"\btrue\b", "yes", e)
    e = re.sub(r"\bfalse\b", "no", e)
    e = re.sub(r"&&", " and ", e)
    e = re.sub(r"\|\|", " or ", e)
    e = re.sub(r"(?<![=!<>])!==", " is not ", e)
    e = re.sub(r"(?<![=!<>])!=", " is not ", e)
    e = re.sub(r"(?<![=!<>])===", " is ", e)
    e = re.sub(r"(?<![=!<>])==", " is ", e)
    e = re.sub(r"(?<![<>=])>=(?!=)", " is at least ", e)
    e = re.sub(r"(?<![<>=])<=", " is at most ", e)
    e = re.sub(r"(?<![<>=])>(?!=)", " is more than ", e)
    e = re.sub(r"(?<![<>=])<", " is less than ", e)
    e = re.sub(r"!", " not ", e)
    if '"' in e or "'" in e:
        e = re.sub(r"\s*\+\s*", " and ", e)      # "Score: " + score
    else:
        e = re.sub(r"\s*\+\s*", " plus ", e)
    e = re.sub(r"\s*-\s*", " minus ", e)
    e = re.sub(r"\s*\*\s*", " times ", e)
    e = re.sub(r"\s*/\s*", " divided by ", e)
    e = re.sub(r"\b(\w+)\s*\.\s*(?:length|size)\s*\(\s*\)", r"the count of \1", e)
    e = re.sub(r"\s+", " ", e).strip()
    return e


def say_line(arg):
    """say "text" from a speak call's argument."""
    return "say " + talk_text(arg)


class Converter:
    def __init__(self, path):
        self.path = path
        self.out = []          # (indent, talk line)
        self.skipped = []      # (line no, source line, reason)
        self.depth = 0
        self.sounds = {}       # variable -> file
        self.indent = 0
        self.loops = []        # stack of loop kinds for repeat/while
        self.block_stack = []  # one entry per open brace: True if it wrote no group
        self.skipped_defs = set()  # commands that were not written
        self.skipping = 0      # inside a block we are not converting at all
        self.defined = set()   # commands this file defines

    # ----- reporting
    def skip(self, line_no, source, reason):
        self.skipped.append((line_no, source.strip(), reason))

    def emit(self, line):
        self.out.append("  " * self.indent + line)

    def done(self):
        self.indent = max(0, self.indent - 1)
        self.emit("done")

    # ----- shared statement rules
    def common(self, stmt, line_no, source):
        """Rules that read the same in both languages. Returns True if used."""
        s = stmt.strip()

        m = re.match(r"^(\w+)\s*\.\s*load\s*\(\s*\"([^\"]+)\"\s*\)$", s)
        if m:
            self.sounds[m.group(1)] = m.group(2)
            return True
        m = re.match(r"^(\w+)\s*\.\s*play\s*\(\s*\)$", s)
        if m:
            f = self.sounds.get(m.group(1))
            if f is None:
                raise Skipped("this plays a sound whose file was never loaded "
                              "with a plain name, so the file is unknown")
            self.emit('play sound "%s"' % f)
            return True
        m = re.match(r"^(\w+)\s*\.\s*stop\s*\(\s*\)$", s)
        if m:
            self.emit("stop every sound")
            return True

        m = re.match(r"^(?:await\s+)?time\s*\.\s*sleep\s*\(\s*([0-9.]+)\s*\)$", s)
        if m:
            self.emit("wait %s seconds" % num(m.group(1)))
            return True
        m = re.match(r"^wait\s*\(\s*([0-9.]+)\s*\)$", s)
        if m:
            ms = float(m.group(1))
            self.emit("wait %s seconds" % num(ms / 1000.0))
            return True
        return False

    # ----- the report
    def report(self):
        lines = []
        lines.append("Converted %d line%s from %s."
                     % (len(self.out), "" if len(self.out) == 1 else "s",
                        os.path.basename(self.path)))
        if not self.out:
            lines.append("Nothing was converted, so the .talk file is empty.")
        if self.skipped:
            lines.append("Skipped %d line%s, each one named below."
                         % (len(self.skipped),
                            "" if len(self.skipped) == 1 else "s"))
            for line_no, source, reason in self.skipped:
                lines.append("Line %d: %s. %s" % (line_no, source, reason))
        else:
            lines.append("Nothing was skipped.")
        return lines


KNOWN_CALLS = {"random", "ticks", "str", "int"}


def unknown_call(expr, conv):
    """The first function an expression calls that easy talker cannot know."""
    for m in re.finditer(r"(\w+)\s*\(", expr):
        name = m.group(1)
        if name in conv.defined or name in KNOWN_CALLS:
            continue
        return name
    return None


def num(text):
    """A number as easy talker should say it: 1 not 1.0."""
    try:
        f = float(text)
    except ValueError:
        return text
    if f == int(f):
        return str(int(f))
    return ("%.3f" % f).rstrip("0").rstrip(".")


# ---------------------------------------------------------------- NVGT / BGT

def convert_nvgt(text, conv):
    lines = strip_nvgt_comments(text)
    for i, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue
        nxt = ""
        for j in range(i, len(lines)):
            if lines[j].strip():
                nxt = lines[j].strip()
                break
        scan_nvgt_line(line, i, conv, nxt.startswith("else"))


def scan_nvgt_line(line, line_no, conv, next_else=False):
    """Walk one line, cutting statements at ; { and } that sit outside
    brackets, so a for header with semicolons in it stays one statement."""
    # if (cond) something; else { something else; }  - all on one line
    m = re.match(r"^if\s*\((.+)\)\s*(.+?);\s*else\s*\{(.*)\}\s*$", line)
    if m and not conv.skipping:
        bad = unknown_call(m.group(1), conv)
        if bad:
            conv.skip(line_no, line,
                      "this asks %s, which easy talker has no word for" % bad)
            return
        conv.emit("if " + talk_text(m.group(1)))
        conv.indent += 1
        handle_nvgt_statement(m.group(2), line_no, conv)
        conv.indent -= 1
        conv.emit("otherwise")
        conv.indent += 1
        for part in m.group(3).split(";"):
            if part.strip():
                handle_nvgt_statement(part, line_no, conv)
        conv.indent -= 1
        conv.emit("done")
        return
    stmt = ""
    depth = 0
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == '"':
            j = line.find('"', i + 1)
            if j == -1:
                stmt += line[i:]
                break
            stmt += line[i:j + 1]
            i = j + 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if depth == 0 and ch == "{" and conv.skipping:
            conv.skipping += 1
            stmt = ""
            i += 1
            continue
        if depth == 0 and ch == "}" and conv.skipping:
            conv.skipping -= 1
            stmt = ""
            i += 1
            continue
        if depth == 0 and ch == "}":
            # a closing brace: the block ends, unless else continues it
            rest = line[i + 1:].strip()
            if rest.startswith("else"):
                if conv.block_stack:
                    conv.block_stack.pop()   # the if closes without a done
                if conv.indent > 0:
                    conv.indent -= 1     # otherwise sits at the if's own level
                conv.block_stack.append(False)
                m = re.match(r"^else\s+if\s*\((.*)\)\s*\{?\s*$", rest)
                if m:
                    conv.emit("otherwise if " + talk_text(m.group(1)))
                    conv.indent += 1
                    rest = ""
                elif rest.startswith("else") and "{" in rest:
                    conv.emit("otherwise")
                    conv.indent += 1
                    rest = rest.split("{", 1)[1].strip()
                elif rest == "else" or rest == "else {":
                    conv.emit("otherwise")
                    conv.indent += 1
                    rest = ""
                i = len(line) - len(rest) if rest else len(line)
                line = rest
                stmt = ""
                continue
            if conv.skipping:
                conv.skipping -= 1
            elif conv.block_stack:
                silent = conv.block_stack.pop()
                if next_else and not silent:
                    # the else on the next line continues this if: no done yet
                    if conv.indent > 0:
                        conv.indent -= 1
                elif not silent:
                    conv.done()
            i += 1
            stmt = ""
            continue
        if depth == 0 and ch in ";{":
            handle_nvgt_block(stmt.strip(), line_no, conv) if ch == "{" else \
                handle_nvgt_statement(stmt.strip(), line_no, conv)
            stmt = ""
            i += 1
            continue
        stmt += ch
        i += 1
    tail = stmt.strip()
    if tail:
        handle_nvgt_statement(tail, line_no, conv)


def handle_nvgt_block(stmt, line_no, conv):
    s = stmt.strip()
    if conv.skipping:
        conv.skipping += 1
        return
    m = re.match(r"^class\s+(\w+)", s)
    if m:
        conv.skip(line_no, s + " {",
                  "easy talker has no classes, so this class and everything in "
                  "it were not converted")
        conv.skipping = 1
        return
    if re.match(r"^void\s+main\s*\(\s*\)$", s):
        conv.block_stack.append(True)   # the program body is the program
        return
    m = re.match(r"^(?:void|bool|int|string|double|float)\s+(\w+)\s*\((.*)\)$", s)
    if m:
        args = m.group(2).strip()
        pieces = [a for a in split_quoted(args) if a]
        if len(pieces) == 1:
            hole = pieces[0].split()[-1]
            conv.defined.add(m.group(1))
            conv.emit("to %s %s" % (m.group(1), hole))
            conv.indent += 1
            conv.block_stack.append(False)
            return
        if args:
            conv.skipped_defs.add(m.group(1))
            conv.skip(line_no, s + " {",
                      "easy talker's own commands take no named arguments yet, "
                      "so this command and its body were not written")
            conv.skipping = 1     # and its body, which has nothing to attach to
            return
        conv.defined.add(m.group(1))
        conv.emit("to " + m.group(1))
        conv.indent += 1
        conv.block_stack.append(False)
        return
    m = re.match(r"^if\s*\((.*)\)$", s)
    if m:
        bad = unknown_call(m.group(1), conv)
        if bad:
            conv.skip(line_no, s + " {",
                      "this asks %s, which easy talker has no word for, so "
                      "the if and its lines were not written" % bad)
            conv.skipping = 1
            return
        conv.emit("if " + talk_text(m.group(1)))
        conv.indent += 1
        conv.block_stack.append(False)
        return
    m = re.match(r"^while\s*\((.*)\)$", s)
    if m:
        bad = unknown_call(m.group(1), conv)
        if bad:
            conv.skip(line_no, s + " {",
                      "this asks %s, which easy talker has no word for, so "
                      "the loop and its lines were not written" % bad)
            conv.skipping = 1
            return
        conv.emit("keep going while " + talk_text(m.group(1)))
        conv.indent += 1
        conv.block_stack.append(False)
        return
    m = re.match(r"^for\s*\(\s*(?:int|uint)\s+(\w+)\s*=\s*0\s*;\s*\1\s*<\s*([^;]+);\s*\1\+\+\s*\)$", s)
    if m:
        conv.emit("repeat %s times" % talk_text(m.group(2)))
        conv.indent += 1
        conv.block_stack.append(False)
        return
    m = re.match(r"^else\s+if\s*\((.*)\)$", s)
    if m:
        conv.emit("otherwise if " + talk_text(m.group(1)))
        conv.indent += 1
        conv.block_stack.append(False)
        return
    if s == "else":
        conv.emit("otherwise")
        conv.indent += 1
        conv.block_stack.append(False)
        return
    if s == "" or s == "{":
        # a bare block belongs to whatever opened it, so it pushes nothing
        return
    conv.skip(line_no, s + " {",
              "this block has no easy talker shape in the converter's rules")
    conv.block_stack.append(True)


def handle_nvgt_statement(stmt, line_no, conv):
    s = stmt.strip().rstrip(";").strip()
    if not s:
        return
    if conv.skipping:
        return
    if s == "else":
        conv.emit("otherwise")
        conv.indent += 1
        conv.block_stack.append(False)
        return
    m = re.match(r"^(sound@|dictionary@|timer|character@|array<[^>]*>@|string\[\]@?)\s+\w+$", s)
    if m:
        raise Skipped("this declares an object or a list, and easy talker has "
                      "no objects; a list is made with a list of ...")
    try:
        if conv.common(s, line_no, stmt):
            return
        m = re.match(r"^(\w+)\+\+$", s)
        if m:
            conv.emit("add 1 to " + m.group(1))
            return
        m = re.match(r"^(\w+)--$", s)
        if m:
            conv.emit("take 1 from " + m.group(1))
            return
        m = re.match(r"^(\w+)\s*\+=?\s*(.+)$", s) if "+=" in s else None
        if m:
            conv.emit("add %s to %s" % (talk_text(m.group(2)), m.group(1)))
            return
        m = re.match(r"^(\w+)\s*-=\s*(.+)$", s)
        if m:
            conv.emit("take %s from %s" % (talk_text(m.group(2)), m.group(1)))
            return
        m = re.match(r"^class\s+(\w+)$", s)
        if m:
            conv.skip(line_no, s, "easy talker has no classes, so this class "
                      "and everything in it were not converted")
            conv.skipping = 1
            return
        m = re.match(r"^(\w+)\s+(\w+)$", s)
        if m and m.group(1) not in ("set", "say", "add", "play", "wait",
                                    "sound", "timer", "dictionary", "if",
                                    "else", "while", "for", "return", "to"):
            raise Skipped("this declares a %s, and easy talker has no such "
                          "type" % m.group(1))
        m = re.match(r"^(\w+)\s*\.\s*load\s*\((?!\s*\")", s)
        if m:
            raise Skipped("the sound file is built from parts, so the "
                          "converter cannot know which file it is")
        # int a = 0, b = 1;  is one line for several names
        m = re.match(r"^(?:string|int|uint|double|float|bool)\s+(\w+)\s*=\s*(.+)$", s)
        if m and "," in m.group(2):
            parts = split_quoted(m.group(2))
            conv.emit("set %s to %s" % (m.group(1), talk_text(parts[0])))
            for extra in parts[1:]:
                mm = re.match(r"^(\w+)\s*=\s*(.+)$", extra)
                if mm:
                    conv.emit("set %s to %s" % (mm.group(1), talk_text(mm.group(2))))
                else:
                    conv.skip(line_no, extra, "this part of a shared "
                              "declaration has no easy talker shape")
            return
        m = re.match(r"^(?:string|int|uint|double|float|bool)\s+(\w+)\s*=\s*(.+)$", s)
        if m:
            conv.emit("set %s to %s" % (m.group(1), talk_text(m.group(2))))
            return
        m = re.match(r"^(\w+)\s*=\s*(.+)$", s)
        if m and not s.startswith("if"):
            conv.emit("set %s to %s" % (m.group(1), talk_text(m.group(2))))
            return
        m = re.match(r"^(\w+)\s*\.\s*load\s*\(\s*\"([^\"]+)\"\s*\)$", s)
        if m:
            conv.sounds[m.group(1)] = m.group(2)
            return
        m = re.match(r"^return\s*(.*)$", s)
        if m:
            body = m.group(1).strip()
            conv.emit("give back" + ((" " + talk_text(body)) if body else ""))
            return
        m = re.match(r"^sound\s+(\w+)$", s)
        if m:
            raise Skipped("this only declares a sound; easy talker plays a "
                          "file directly, so there is nothing to write")
        if "key_pressed" in s or "key_down" in s:
            raise Skipped("checking a key inside a line has no easy talker "
                          "shape; use wait for the key ..., or when the key "
                          "... is pressed")
        m = re.match(r"^read_line\s*\(\s*\)$", s)
        if m:
            raise Skipped("reading a line on its own has no easy talker "
                          "shape; write ask \"...\" and keep the answer as a "
                          "name")
        # a function header on its own line, with the brace on the next one
        m = re.match(r"^(?:void|bool|int|string|double|float)\s+(\w+)\s*\((.*)\)$", s)
        if m:
            handle_nvgt_block(s, line_no, conv)
            return
        # declarations with no value yet
        m = re.match(r"^(int|uint|int64|uint64|double|float|bool|string)\s+(\w+)$", s)
        if m:
            typ, name = m.group(1), m.group(2)
            conv.emit("set %s to %s" % (name, '""' if typ == "string" else
                                        ("no" if typ == "bool" else "0")))
            return
        m = re.match(r"^const\s+\w+\s+(\w+)\s*=\s*(.+)$", s)
        if m:
            conv.emit("set %s to %s" % (m.group(1), talk_text(m.group(2))))
            return
        if s == "continue":
            conv.emit("skip")
            return
        if s == "break":
            conv.emit("stop")
            return
        m = re.match(r"^#include\s*(.+)$", s)
        if m:
            target = m.group(1).strip()
            if target.lower().endswith(".talk"):
                conv.emit("include " + target)
            else:
                raise Skipped("this pulls in an NVGT include, which easy talker "
                              "cannot read; the words it needs are built in")
            return
        if s.startswith("#"):
            raise Skipped("a preprocessor line has no easy talker shape")
        m = re.match(r"^@?(\w+)\s*=\s*(.+)$", s)
        if m:
            conv.emit("set %s to %s" % (m.group(1), talk_text(m.group(2))))
            return
        m = re.match(r"^case\s+(.+):$", s)
        if m:
            raise Skipped("easy talker has no switch; write if and otherwise "
                          "for each case")
        # one line if / else / while with the body on the same line
        m = re.match(r"^if\s*\((.+)\)\s+(.+)$", s)
        if m:
            bad = unknown_call(m.group(1), conv)
            if bad:
                raise Skipped("this asks %s, which easy talker has no word for"
                              % bad)
            conv.emit("if " + talk_text(m.group(1)))
            conv.indent += 1
            handle_nvgt_statement(m.group(2), line_no, conv)
            conv.done()
            return
        m = re.match(r"^else\s+(.+)$", s)
        if m:
            conv.emit("otherwise")
            conv.indent += 1
            handle_nvgt_statement(m.group(1), line_no, conv)
            conv.done()
            return
        m = re.match(r"^while\s*\((.+)\)\s+(.+)$", s)
        if m:
            conv.emit("keep going while " + talk_text(m.group(1)))
            conv.indent += 1
            handle_nvgt_statement(m.group(2), line_no, conv)
            conv.done()
            return
        m = re.match(r"^(\w+)\s*\.\s*insert_last\s*\((.*)\)$", s)
        if m:
            conv.emit("add %s to %s" % (talk_text(m.group(2)), m.group(1)))
            return
        m = re.match(r"^(\w+)\s*\.\s*(resize|remove_at|remove_last|sort|delete_at)\s*\((.*)\)$", s)
        if m:
            raise Skipped("easy talker's lists have no %s; a list is made with "
                          "a list of ... and changed with add" % m.group(2))
        m = re.match(r"^(\w+)\s*\.\s*speak\s*\((.*)\)$", s)
        if m:
            args = split_quoted(m.group(2))
            conv.emit(say_line(args[0]) if args else "say \"\"")
            return
        m = re.match(r"^(\w+)\s*\((.*)\)$", s)
        if m and m.group(1) in SPEAK_CALLS:
            args = split_quoted(m.group(2))
            if args:
                conv.emit(say_line(args[0]))
            return
        m = re.match(r"^(\w+)\s*\((.*)\)$", s)
        if m:
            if m.group(1) in conv.skipped_defs:
                raise Skipped("this calls %s, which was not converted" % m.group(1))
            if m.group(1) not in conv.defined:
                raise Skipped("this calls %s, which is not a command in this "
                              "file, so easy talker would not know it"
                              % m.group(1))
            conv.emit("%s %s" % (m.group(1), talk_text(m.group(2))))
            return
        m = re.match(r"^(\w+)\s*\.\s*(\w+)\s*\((.*)\)$", s)
        if m:
            raise Skipped("calling a method on a sound or object has no rule "
                          "here; write the line by hand")
        raise Skipped("no rule for this line")
    except Skipped as e:
        conv.skip(line_no, stmt, str(e))


# ---------------------------------------------------------------- Python

def convert_python(text, conv):
    raw_lines = text.splitlines()
    stack = []            # blocks we have opened: {"indent": n, "kind": ...}
    skip_until = None
    for i, raw in enumerate(raw_lines, start=1):
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        code = raw.strip()
        if skip_until is not None:
            if indent > skip_until:
                continue
            skip_until = None
        is_else = bool(re.match(r"^(else|elif)\b", code))
        # an else belongs to the if just above it: close that if without done
        if is_else and stack and stack[-1]["indent"] == indent + 1 \
                and stack[-1]["kind"] == "if":
            stack.pop()
            conv.indent = max(0, conv.indent - 1)
        else:
            while stack and indent < stack[-1]["indent"]:
                stack.pop()
                conv.done()
        try:
            kind = handle_python(code, i, conv, stack, indent)
        except Skipped as e:
            conv.skip(i, code, str(e))
            if code.endswith(":"):
                skip_until = indent
            continue
        if kind:
            stack.append({"indent": indent + 1, "kind": kind})


def handle_python(code, line_no, conv, stack, indent):
    body = code[:-1].strip() if code.endswith(":") else code

    m = re.match(r"^(?:import|from)\s+\S+", body)
    if m:
        raise Skipped("easy talker has no imports; the words it needs are "
                      "built in")

    m = re.match(r"^def\s+(\w+)\s*\((.*)\)$", body)
    if m:
        args = m.group(2).strip()
        if args:
            conv.skipped_defs.add(m.group(1))
            raise Skipped("easy talker's own commands take no named arguments "
                          "yet, so this command and its body were not written")
        conv.emit("to " + m.group(1))
        conv.indent += 1
        return "def"

    m = re.match(r"^if\s+(.+)$", body)
    if m:
        conv.emit("if " + talk_text(m.group(1)))
        conv.indent += 1
        conv.block_stack.append(False)
        return "if"
    m = re.match(r"^elif\s+(.+)$", body)
    if m:
        conv.emit("otherwise if " + talk_text(m.group(1)))
        conv.indent += 1
        conv.block_stack.append(False)
        return "if"
    if body == "else":
        conv.emit("otherwise")
        conv.indent += 1
        return "if"
    m = re.match(r"^while\s+(.+)$", body)
    if m:
        conv.emit("keep going while " + talk_text(m.group(1)))
        conv.indent += 1
        conv.block_stack.append(False)
        return "loop"
    m = re.match(r"^for\s+(\w+)\s+in\s+range\s*\(\s*(.+?)\s*\)$", body)
    if m:
        conv.emit("repeat %s times" % talk_text(m.group(2)))
        conv.indent += 1
        conv.block_stack.append(False)
        return "loop"
    m = re.match(r"^for\s+(\w+)\s+in\s+(.+)$", body)
    if m:
        conv.emit("for each %s in %s" % (m.group(1), talk_text(m.group(2))))
        conv.indent += 1
        return "loop"

    if conv.common(body, line_no, code):
        return False

    if re.search(r"\b(str|int|float|repr|len)\s*\(", body):
        raise Skipped("turning a value into text has no easy talker shape; "
                      "names and numbers already join with and")
    m = re.match(r"^print\s*\((.*)\)$", body)
    if m:
        conv.emit(say_line(m.group(1)))
        return None
    m = re.match(r"^input\s*\((.*)\)$", body)
    if m:
        raise Skipped("input on its own asks a question but keeps no answer; "
                      "write ask \"...\" and keep the answer as a name")
    m = re.match(r"^(\w+)\s*=\s*input\s*\((.*)\)$", body)
    if m:
        conv.emit('ask %s and keep the answer as %s'
                  % (talk_text(m.group(2)) or '""', m.group(1)))
        return False
    m = re.match(r"^(\w+)\s*=\s*range\s*\(.*\)$", body)
    if m:
        raise Skipped("a range kept in a name has no easy talker shape")
    m = re.match(r"^(\w+)\s*=\s*(.+)$", body)
    if m:
        conv.emit("set %s to %s" % (m.group(1), talk_text(m.group(2))))
        return False
    m = re.match(r"^return\s*(.*)$", body)
    if m:
        rest = m.group(1).strip()
        conv.emit("give back" + ((" " + talk_text(rest)) if rest else ""))
        return False
    m = re.match(r"^(\w+)\s*\.\s*play\s*\(\s*\"([^\"]+)\"\s*\)$", body)
    if m:
        conv.emit('play sound "%s"' % m.group(2))
        return False
    if "key" in body and ("msvcrt" in body or "getch" in body
                          or "keyboard" in body):
        raise Skipped("reading a key this way has no easy talker shape; use "
                      "wait for a key and keep it as pressed")
    if re.search(r"\b(str|int|float|repr|len)\s*\(", body):
        raise Skipped("turning a value into text has no easy talker shape; "
                      "names and numbers already join with and")
    m = re.match(r"^(\w+)\s*\((.*)\)$", body)
    if m:
        if m.group(1) in conv.skipped_defs:
            raise Skipped("this calls %s, which was not converted" % m.group(1))
        if m.group(1) not in conv.defined:
            raise Skipped("this calls %s, which is not a command in this "
                          "file, so easy talker would not know it"
                          % m.group(1))
        arg = talk_text(m.group(2))
        conv.emit(m.group(1) + ((" " + arg) if arg else ""))
        return None
    raise Skipped("no rule for this line")


# ---------------------------------------------------------------- main

def convert(path, out_path=None, write_say=True):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    ext = os.path.splitext(path)[1].lower()
    conv = Converter(path)
    if ext in (".py",):
        for m in re.finditer(r"(?m)^\s*def\s+(\w+)\s*\(", text):
            conv.defined.add(m.group(1))
    elif ext in (".nvgt", ".bgt", ".as", ".txt"):
        for m in re.finditer(r"(?m)^\s*(?:void|bool|int|uint|double|float|"
                             r"string)\s+(\w+)\s*\(", text):
            conv.defined.add(m.group(1))
    if ext in (".py",):
        convert_python(text, conv)
    elif ext in (".nvgt", ".bgt", ".as", ".txt"):
        convert_nvgt(text, conv)
    else:
        raise SystemExit("I do not know this kind of file: %s. I can read "
                         ".nvgt, .bgt and .py." % ext)
    while conv.indent > 0:
        conv.done()
    report = conv.report()
    if out_path is None:
        out_path = os.path.splitext(path)[0] + ".talk"
    if out_path == "":
        return report, None
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(conv.out) + ("\n" if conv.out else ""))
    say_path = None
    if write_say:
        say_path = os.path.splitext(out_path)[0] + ".report.talk"
        with open(say_path, "w", encoding="utf-8") as f:
            for line in report:
                f.write('say "%s"\n' % line.replace('"', "'"))
    return report, out_path


def main(argv):
    args = [a for a in argv[1:]]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    path = args[0]
    out_path = None
    write_say = True
    i = 1
    while i < len(args):
        a = args[i]
        if a == "-o" and i + 1 < len(args):
            out_path = args[i + 1]
            i += 2
        elif a == "--report":
            out_path = ""
            i += 1
        elif a == "--no-say":
            write_say = False
            i += 1
        else:
            print("I do not know the option %s." % a)
            return 2
    if not os.path.isfile(path):
        print("I can't find %s." % path)
        return 2
    report, written = convert(path, out_path, write_say)
    for line in report:
        print(line)
    if written:
        print("Wrote %s." % written)
        if write_say:
            print("To hear this report, run the easy talker program "
                  "%s." % os.path.splitext(written)[0] + ".report.talk")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
