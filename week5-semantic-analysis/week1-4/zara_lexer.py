"""Week 2 - Regular-expression lexical analyzer for Zara.

Token kinds produced:
    KEYWORD  if else do while for func return class extends new
    TYPE     int float string array stack          (data-type keywords)
    ID       identifiers
    INT / FLOAT / STRING                           (literals)
    OP       =  ==  *  /  -  >                     (Zara's operators)
    DELIM    ( ) { } [ ] , ; .
    EOF

Lexical errors (collected, scanning continues after each one):
    unknown character / unsupported operator (e.g. + < !)
    malformed number   (12abc, 1.2.3)
    unterminated string literal
    unterminated block comment
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

KEYWORDS = {"if", "else", "do", "while", "for", "func", "return",
            "class", "extends", "new"}
TYPE_KEYWORDS = {"int", "float", "string", "array", "stack"}

# Order matters: the first alternative that matches at a position wins.
TOKEN_SPEC = [
    ("COMMENT",     r"//[^\n]*|/\*[\s\S]*?\*/"),
    ("BAD_COMMENT", r"/\*[\s\S]*"),                       # never closed
    ("NEWLINE",     r"\n"),
    ("WS",          r"[ \t\r\f\v]+"),
    ("BAD_NUMBER",  r"\d+(?:\.\d+){2,}|\d+(?:\.\d+)?[A-Za-z_]\w*"),
    ("FLOAT",       r"\d+\.\d+"),
    ("INT",         r"\d+"),
    ("STRING",      r'"(?:\\.|[^"\\\n])*"'),
    ("BAD_STRING",  r'"[^\n]*'),                          # no closing quote
    ("ID",          r"[A-Za-z_]\w*"),
    ("OP",          r"==|=|\*|/|-|>"),
    ("DELIM",       r"[(){}\[\],;.]"),
    ("MISMATCH",    r"."),
]
MASTER_RE = re.compile("|".join(f"(?P<{name}>{pat})" for name, pat in TOKEN_SPEC))

UNSUPPORTED_OPS = set("+<%!&|^~")


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    col: int

    def __str__(self) -> str:
        return f"{self.line:>3}:{self.col:<3} {self.kind:<8} {self.value}"


@dataclass(frozen=True)
class LexError:
    message: str
    line: int
    col: int
    lexeme: str

    def __str__(self) -> str:
        return f"Lexical error at line {self.line}, col {self.col}: {self.message}"


class Lexer:
    def __init__(self, source: str) -> None:
        self.source = source

    def tokenize(self) -> Tuple[List[Token], List[LexError]]:
        tokens: List[Token] = []
        errors: List[LexError] = []
        line, line_start = 1, 0

        for m in MASTER_RE.finditer(self.source):
            kind, text = m.lastgroup, m.group()
            col = m.start() - line_start + 1

            if kind in ("WS", "NEWLINE", "COMMENT"):
                pass
            elif kind == "ID":
                if text in KEYWORDS:
                    tokens.append(Token("KEYWORD", text, line, col))
                elif text in TYPE_KEYWORDS:
                    tokens.append(Token("TYPE", text, line, col))
                else:
                    tokens.append(Token("ID", text, line, col))
            elif kind in ("INT", "FLOAT", "STRING", "OP", "DELIM"):
                tokens.append(Token(kind, text, line, col))
            elif kind == "BAD_NUMBER":
                errors.append(LexError(f"Malformed number '{text}'", line, col, text))
            elif kind == "BAD_STRING":
                errors.append(LexError("Unterminated string literal", line, col, text))
            elif kind == "BAD_COMMENT":
                errors.append(LexError("Unterminated block comment", line, col, text[:10]))
            elif kind == "MISMATCH":
                if text in UNSUPPORTED_OPS:
                    msg = f"Operator '{text}' is not part of Zara (supported: = == * / - >)"
                else:
                    msg = f"Unexpected character {text!r}"
                errors.append(LexError(msg, line, col, text))

            if "\n" in text:                      # keep line/column bookkeeping right
                line += text.count("\n")
                line_start = m.start() + text.rfind("\n") + 1

        tokens.append(Token("EOF", "", line, len(self.source) - line_start + 1))
        return tokens, errors
