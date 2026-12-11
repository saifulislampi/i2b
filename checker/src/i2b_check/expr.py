"""Tokenizer and parser for contract assertions and vars.

Closed vocabulary (schema 0.1):

  assertion := expr
             | expr CMP expr                  CMP: == != < <= > >=
             | expr "in" "[" expr "," expr "]"
             | expr "has" "[" item ("," item)* "]"
             | expr "~=" expr "within" expr
  expr      := term (("+" | "-") term)*
  term      := atom (("*" | "/") atom)*
  atom      := NUMBER [SIZE] | STRING | REF | NAME | call | "(" expr ")" | "-" atom
  call      := NAME "(" STRING ")" ["." NAME]*      e.g. inputs("data/*/*.nc").count
  NAME      := dotted identifier, e.g. monthly.sst_c.max
  REF       := path.csv:column, e.g. expected/one_month.csv:sst_c

Parsing produces a small tree of tuples. Evaluation lives in evaluate.py.
"""

import re

SIZES = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}

TOKEN_RE = re.compile(
    r"""
    \s*(?:
      (?P<REF>[A-Za-z0-9_./-]+\.csv:[A-Za-z_][A-Za-z0-9_]*)
    | (?P<NUMBER>\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)(?P<SIZE>KB|MB|GB|B)?\b
    | (?P<STRING>"[^"]*")
    | (?P<ATTR>\.[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)
    | (?P<OP>==|!=|<=|>=|~=|<|>|\+|-|\*|/|\(|\)|\[|\]|,)
    | (?P<NAME>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)
    )""",
    re.VERBOSE,
)

KEYWORDS = {"in", "has", "within"}
CMP_OPS = {"==", "!=", "<", "<=", ">", ">="}


class ParseError(ValueError):
    pass


def tokenize(text):
    pos, tokens = 0, []
    text = text.strip()
    while pos < len(text):
        m = TOKEN_RE.match(text, pos)
        if not m or m.end() == pos:
            raise ParseError(f"cannot read near: {text[pos:pos + 20]!r}")
        pos = m.end()
        if m.group("REF"):
            tokens.append(("REF", m.group("REF")))
        elif m.group("NUMBER"):
            value = float(m.group("NUMBER")) * SIZES.get(m.group("SIZE") or "B", 1)
            tokens.append(("NUM", value))
        elif m.group("STRING"):
            tokens.append(("STR", m.group("STRING")[1:-1]))
        elif m.group("ATTR"):
            tokens.append(("ATTR", m.group("ATTR")[1:]))
        elif m.group("OP"):
            tokens.append(("OP", m.group("OP")))
        else:
            name = m.group("NAME")
            tokens.append(("KW", name) if name in KEYWORDS else ("NAME", name))
    return tokens


class Parser:
    def __init__(self, text):
        self.text = text
        self.tokens = tokenize(text)
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else ("END", None)

    def take(self, kind=None, value=None):
        tok = self.peek()
        if kind and tok[0] != kind or value is not None and tok[1] != value:
            want = value or kind
            raise ParseError(f"expected {want!r}, got {tok[1]!r} in: {self.text}")
        self.i += 1
        return tok

    def done(self):
        if self.peek()[0] != "END":
            raise ParseError(f"unexpected {self.peek()[1]!r} in: {self.text}")

    # assertion level
    def assertion(self):
        left = self.expr()
        tok = self.peek()
        if tok == ("OP", "~="):
            self.take()
            right = self.expr()
            self.take("KW", "within")
            tol = self.expr()
            node = ("approx", left, right, tol)
        elif tok[0] == "OP" and tok[1] in CMP_OPS:
            self.take()
            node = ("cmp", tok[1], left, self.expr())
        elif tok == ("KW", "in"):
            self.take()
            self.take("OP", "[")
            low = self.expr()
            self.take("OP", ",")
            high = self.expr()
            self.take("OP", "]")
            node = ("in", left, low, high)
        elif tok == ("KW", "has"):
            self.take()
            self.take("OP", "[")
            items = [self.item()]
            while self.peek() == ("OP", ","):
                self.take()
                items.append(self.item())
            self.take("OP", "]")
            node = ("has", left, items)
        else:
            node = ("truthy", left)
        self.done()
        return node

    def item(self):
        tok = self.take()
        if tok[0] in ("NAME", "STR"):
            return tok[1]
        if tok[0] == "NUM":
            return tok[1]
        raise ParseError(f"bad list item {tok[1]!r} in: {self.text}")

    # arithmetic
    def expr(self):
        node = self.term()
        while self.peek() in (("OP", "+"), ("OP", "-")):
            op = self.take()[1]
            node = ("arith", op, node, self.term())
        return node

    def term(self):
        node = self.atom()
        while self.peek() in (("OP", "*"), ("OP", "/")):
            op = self.take()[1]
            node = ("arith", op, node, self.atom())
        return node

    def atom(self):
        tok = self.peek()
        if tok == ("OP", "-"):
            self.take()
            return ("arith", "-", ("num", 0.0), self.atom())
        if tok == ("OP", "("):
            self.take()
            node = self.expr()
            self.take("OP", ")")
            return node
        if tok[0] == "NUM":
            self.take()
            return ("num", tok[1])
        if tok[0] == "STR":
            self.take()
            return ("str", tok[1])
        if tok[0] == "REF":
            self.take()
            path, col = tok[1].rsplit(":", 1)
            return ("ref", path, col)
        if tok[0] == "NAME":
            self.take()
            if self.peek() == ("OP", "("):
                self.take()
                arg = self.take("STR")[1]
                self.take("OP", ")")
                attrs = []
                if self.peek()[0] == "ATTR":
                    attrs = self.take()[1].split(".")
                return ("call", tok[1], arg, attrs)
            return ("name", tok[1])
        raise ParseError(f"unexpected {tok[1]!r} in: {self.text}")


def parse_assertion(text):
    return Parser(text).assertion()


def parse_expr(text):
    p = Parser(text)
    node = p.expr()
    p.done()
    return node
