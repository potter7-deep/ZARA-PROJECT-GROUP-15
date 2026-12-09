"""Week 4 - Bottom-up (shift-reduce, SLR(1)) parser for Zara.

The parser is table driven.  `build_tables()` takes the grammar below,
constructs the LR(0) item-set automaton, computes FIRST/FOLLOW and fills the
ACTION / GOTO tables.  `LRParser.parse()` then runs the classic loop:

    shift  s   push the token and go to state s
    reduce r   pop |rhs| states, push the left-hand side via GOTO
    accept     input fully reduced to the start symbol
    error      empty table cell -> report line/col and the tokens expected

Ambiguity
---------
The expression and if/else rules are written in the natural *ambiguous* form
(`expr -> expr OP expr`).  That produces shift/reduce conflicts, which are
resolved when the tables are built:

  1. Operator precedence / associativity (PRECEDENCE below).  Compare the
     precedence of the rule about to be reduced with that of the lookahead
     token: higher rule -> reduce, higher token -> shift, equal -> reduce if
     left-associative, shift if right-associative.
  2. Anything left over (the dangling `else`) is resolved by the default
     yacc rule: prefer SHIFT, so `else` binds to the nearest `if`.

Every conflict and the way it was resolved is kept in `Tables.conflicts`.

Terminals are the token *values* for keywords, operators and delimiters, and
the token *kinds* ID, INT, FLOAT, STRING, TYPE for the rest; `$` is end of input.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from zara_lexer import Lexer, Token
from zara_parser import Node, _found

# --------------------------------------------------------------------------
# Grammar.  "lhs -> sym sym ..." ; "eps" alone is the empty production;
# a trailing "%prec TOKEN" gives the rule the precedence of TOKEN.
# --------------------------------------------------------------------------
GRAMMAR_TEXT = """
program    -> decls
decls      -> decls decl | eps
decl       -> classDecl | funcDecl | varDecl | stmt

classDecl  -> class ID classBody | class ID extends ID classBody
classBody  -> { members }
members    -> members member | eps
member     -> varDecl | funcDecl

funcDecl   -> func type ID ( params ) block | func ID ( params ) block
params     -> paramList | eps
paramList  -> paramList , type ID | type ID
type       -> TYPE | ID
varDecl    -> type ID ; | type ID = expr ;

stmt       -> block | ifStmt | doWhile | forStmt | returnStmt | expr ;
block      -> { items }
items      -> items item | eps
item       -> varDecl | stmt
ifStmt     -> if ( expr ) stmt | if ( expr ) stmt else stmt
doWhile    -> do stmt while ( expr ) ;
forStmt    -> for ( forInit forCond ; forStep ) stmt
forInit    -> varDecl | expr ; | ;
forCond    -> expr | eps
forStep    -> expr | eps
returnStmt -> return ; | return expr ;

expr       -> expr = expr | expr == expr | expr > expr | expr - expr
            | expr * expr | expr / expr | - expr %prec UMINUS
            | expr ( args ) | expr . ID | expr [ expr ]
            | INT | FLOAT | STRING | ID | ( expr ) | [ args ]
            | new ID ( args )
args       -> argList | eps
argList    -> argList , expr | expr
"""

# lowest -> highest binding.  `else` is lower than `if`'s rule so it is
# *not* given a level; the dangling else is settled by the default shift.
PRECEDENCE: List[Tuple[str, List[str]]] = [
    ("right", ["="]),
    ("left", ["=="]),
    ("left", [">"]),
    ("left", ["-"]),
    ("left", ["*", "/"]),
    ("right", ["UMINUS"]),
    ("left", ["(", ".", "["]),
]
PREC: Dict[str, Tuple[int, str]] = {
    tok: (level, assoc) for level, (assoc, toks) in enumerate(PRECEDENCE) for tok in toks
}

EOF = "$"
Production = Tuple[str, Tuple[str, ...], Optional[str]]   # lhs, rhs, %prec token


def parse_grammar(text: str) -> List[Production]:
    prods: List[Production] = []
    lhs = None
    body = ""
    for raw in text.strip().splitlines() + ["x -> x"]:        # sentinel flushes the last rule
        line = raw.strip()
        if not line:
            continue
        if "->" in line and not line.startswith("|"):
            if lhs is not None:
                _add_alternatives(prods, lhs, body)
            lhs, body = [s.strip() for s in line.split("->", 1)]
        else:
            body += " " + line
    return prods


def _add_alternatives(prods: List[Production], lhs: str, body: str) -> None:
    # split on '|' only when it is a standalone token ('|' is not a Zara operator)
    alts, cur = [], []
    for sym in body.split():
        if sym == "|":
            alts.append(cur); cur = []
        else:
            cur.append(sym)
    alts.append(cur)
    for alt in alts:
        prec = None
        if "%prec" in alt:
            i = alt.index("%prec")
            prec, alt = alt[i + 1], alt[:i]
        rhs = tuple(s for s in alt if s != "eps")
        prods.append((lhs, rhs, prec))


PRODUCTIONS: List[Production] = [("S'", ("program",), None)] + parse_grammar(GRAMMAR_TEXT)
NONTERMINALS: Set[str] = {p[0] for p in PRODUCTIONS}
TERMINALS: Set[str] = {s for _, rhs, _ in PRODUCTIONS for s in rhs if s not in NONTERMINALS} | {EOF}


# --------------------------------------------------------------------------
# Table construction
# --------------------------------------------------------------------------
Item = Tuple[int, int]          # (production index, dot position)


class Tables:
    def __init__(self) -> None:
        self.action: Dict[Tuple[int, str], Tuple[str, int]] = {}
        self.goto: Dict[Tuple[int, str], int] = {}
        self.conflicts: List[str] = []
        self.n_states = 0
        self.states: List[frozenset] = []
        self.follow: Dict[str, Set[str]] = {}


def _first_follow() -> Dict[str, Set[str]]:
    nullable: Set[str] = set()
    first: Dict[str, Set[str]] = {s: {s} for s in TERMINALS}
    first.update({n: set() for n in NONTERMINALS})
    changed = True
    while changed:
        changed = False
        for lhs, rhs, _ in PRODUCTIONS:
            before = (len(first[lhs]), lhs in nullable)
            for sym in rhs:
                first[lhs] |= first[sym]
                if sym not in nullable:
                    break
            else:
                nullable.add(lhs)
            if (len(first[lhs]), lhs in nullable) != before:
                changed = True

    follow: Dict[str, Set[str]] = {n: set() for n in NONTERMINALS}
    follow["S'"].add(EOF)
    changed = True
    while changed:
        changed = False
        for lhs, rhs, _ in PRODUCTIONS:
            for i, sym in enumerate(rhs):
                if sym not in NONTERMINALS:
                    continue
                before = len(follow[sym])
                for nxt in rhs[i + 1:]:
                    follow[sym] |= first[nxt]
                    if nxt not in nullable:
                        break
                else:
                    follow[sym] |= follow[lhs]
                changed |= len(follow[sym]) != before
    return follow


def _prod_prec(idx: int) -> Optional[Tuple[int, str]]:
    _, rhs, prec = PRODUCTIONS[idx]
    if prec:
        return PREC[prec]
    for sym in reversed(rhs):                       # precedence of the last terminal
        if sym in PREC:
            return PREC[sym]
    return None


def build_tables() -> Tables:
    by_lhs: Dict[str, List[int]] = {}
    for i, (lhs, _, _) in enumerate(PRODUCTIONS):
        by_lhs.setdefault(lhs, []).append(i)

    def closure(items: Set[Item]) -> frozenset:
        result, work = set(items), list(items)
        while work:
            p, dot = work.pop()
            rhs = PRODUCTIONS[p][1]
            if dot < len(rhs) and rhs[dot] in NONTERMINALS:
                for q in by_lhs[rhs[dot]]:
                    if (q, 0) not in result:
                        result.add((q, 0)); work.append((q, 0))
        return frozenset(result)

    start = closure({(0, 0)})
    states, index, edges = [start], {start: 0}, {}
    i = 0
    while i < len(states):
        moves: Dict[str, Set[Item]] = {}
        for p, dot in states[i]:
            rhs = PRODUCTIONS[p][1]
            if dot < len(rhs):
                moves.setdefault(rhs[dot], set()).add((p, dot + 1))
        for sym, kernel in sorted(moves.items()):
            target = closure(kernel)
            if target not in index:
                index[target] = len(states); states.append(target)
            edges[(i, sym)] = index[target]
        i += 1

    follow = _first_follow()
    t = Tables()
    t.n_states = len(states)
    t.states, t.follow = states, follow

    def put(state: int, tok: str, new: Tuple[str, int]) -> None:
        old = t.action.get((state, tok))
        if old is None or old == new:
            t.action[(state, tok)] = new
            return
        t.action[(state, tok)] = _resolve(t, state, tok, old, new)

    for (s, sym), target in edges.items():
        if sym in NONTERMINALS:
            t.goto[(s, sym)] = target
        else:
            put(s, sym, ("shift", target))
    for s, items in enumerate(states):
        for p, dot in items:
            if dot == len(PRODUCTIONS[p][1]):
                if p == 0:
                    put(s, EOF, ("accept", 0))
                else:
                    for tok in follow[PRODUCTIONS[p][0]]:
                        put(s, tok, ("reduce", p))
    return t


def prod_str(idx: int) -> str:
    lhs, rhs, _ = PRODUCTIONS[idx]
    return f"{lhs} -> {' '.join(rhs) if rhs else 'ε'}"


def _resolve(t: Tables, state: int, tok: str, a: Tuple[str, int], b: Tuple[str, int]) -> Tuple[str, int]:
    """Resolve one table-cell conflict and log how."""
    shift = a if a[0] == "shift" else b if b[0] == "shift" else None
    reduces = [x for x in (a, b) if x[0] == "reduce"]
    if shift is None:                                              # reduce/reduce
        keep = min(reduces, key=lambda x: x[1])
        t.conflicts.append(f"state {state}, on '{tok}': reduce/reduce between "
                           f"[{prod_str(a[1])}] and [{prod_str(b[1])}] -> chose the earlier rule")
        return keep
    red = reduces[0]
    rp, tp = _prod_prec(red[1]), PREC.get(tok)
    if rp and tp:
        if rp[0] > tp[0] or (rp[0] == tp[0] and tp[1] == "left"):
            why = "rule binds tighter" if rp[0] > tp[0] else "equal precedence, left-associative"
            choice = red
        else:
            why = "token binds tighter" if rp[0] < tp[0] else "equal precedence, right-associative"
            choice = shift
        t.conflicts.append(f"state {state}, on '{tok}': shift/reduce [{prod_str(red[1])}] "
                           f"-> {choice[0].upper()} ({why})")
        return choice
    t.conflicts.append(f"state {state}, on '{tok}': shift/reduce [{prod_str(red[1])}] "
                       f"-> SHIFT (no precedence; default prefers shift, e.g. dangling else)")
    return shift


# --------------------------------------------------------------------------
# The parser driver
# --------------------------------------------------------------------------
# (rule, expected terminal) -> phrase used in "Expected 'X' <phrase>, found ..."
CONTEXT = {
    ("ifStmt", "("): "after 'if'",
    ("ifStmt", ")"): "after if condition",
    ("doWhile", "while"): "after do-body",
    ("doWhile", "("): "after 'while'",
    ("doWhile", ")"): "after do-while condition",
    ("doWhile", ";"): "after do-while",
    ("forStmt", "("): "after 'for'",
    ("forCond", ";"): "after for-condition",
    ("forStmt", ";"): "after for-condition",
    ("forStmt", ")"): "after for-clauses",
    ("returnStmt", ";"): "after return",
    ("varDecl", ";"): "after variable declaration",
    ("stmt", ";"): "after expression",
    ("funcDecl", "("): "after function name",
    ("funcDecl", ")"): "after parameters",
    ("classBody", "}"): "to close class body",
    ("block", "}"): "to close block",
}


MEMBER_ITEM = (next(i for i, p in enumerate(PRODUCTIONS) if p[:2] == ("members", ("members", "member"))), 1)

CLASS_OPEN_ITEM = (next(i for i, p in enumerate(PRODUCTIONS) if p[0] == "classBody"), 1)


class LRParseError(Exception):
    def __init__(self, message: str, token: Token) -> None:
        self.message, self.token = message, token
        super().__init__(f"Syntax error at line {token.line}, col {token.col}: {message}")


def terminal_of(tok: Token) -> str:
    if tok.kind == "EOF":
        return EOF
    return tok.kind if tok.kind in ("ID", "INT", "FLOAT", "STRING", "TYPE") else tok.value


class LRParser:
    def __init__(self, tables: Optional[Tables] = None) -> None:
        self.t = tables or build_tables()

    def parse(self, tokens: List[Token], trace: Optional[List[str]] = None) -> Node:
        t = self.t
        states = [0]
        nodes: List[Node] = []
        names: List[str] = []
        starts: List[Token] = []          # first token of each stack symbol (for error positions)
        pos = 0
        while True:
            tok = tokens[pos]
            la = terminal_of(tok)
            act = t.action.get((states[-1], la))
            if trace is not None:
                what = ("ERROR" if act is None else f"shift -> state {act[1]}" if act[0] == "shift"
                        else f"reduce {prod_str(act[1])}" if act[0] == "reduce" else "accept")
                trace.append(f"{' '.join(names[-8:]) or '·':<40} | {la:<6} | {what}")
            if act is None:
                bad = self._bad_class_member(states, names, starts, tok)
                if bad:
                    raise LRParseError(*bad)
                raise LRParseError(self._message(self._settle(states), tok), tok)
            kind, arg = act
            if kind == "shift":
                states.append(arg)
                nodes.append(Node("Token", tok.value if tok.kind != "EOF" else "$", line=tok.line))
                starts.append(tok)
                names.append(la)
                pos += 1
            elif kind == "reduce":
                lhs, rhs, _ = PRODUCTIONS[arg]
                n = len(rhs)
                kids = nodes[len(nodes) - n:] if n else []
                first = starts[len(starts) - n] if n else tok
                if n:
                    del states[-n:], nodes[-n:], names[-n:], starts[-n:]
                self._check_assignment(lhs, rhs, kids, tok)
                line = kids[0].line if kids else tok.line
                nodes.append(Node(lhs, children=kids, line=line))
                names.append(lhs)
                starts.append(first)
                states.append(t.goto[(states[-1], lhs)])
            else:
                return nodes[0]

    @staticmethod
    def _check_assignment(lhs: str, rhs: Tuple[str, ...], kids: List[Node], tok: Token) -> None:
        # `expr = expr` is accepted by the grammar; here we insist the target is assignable.
        if lhs == "expr" and len(rhs) == 3 and rhs[1] == "=":
            target = kids[0]
            ok = (len(target.children) == 1 and target.children[0].value is not None
                  and target.children[0].kind == "Token" and target.children[0].value.isidentifier()) \
                or (len(target.children) == 3 and target.children[1].value in (".", "[")) \
                or (len(target.children) == 4 and target.children[1].value == "[")
            if not ok:
                raise LRParseError("Invalid assignment target", tok)

    def _bad_class_member(self, states, names, starts, tok):
        """Same diagnosis as the recursive-descent parser for a class-body entry that is
        neither a field (`type ID ...`) nor a method (`func ...`), e.g. `x = 5;`."""
        for depth in (0, 1):
            i = len(states) - 1 - depth
            if i < 0 or not ({MEMBER_ITEM, CLASS_OPEN_ITEM} & self.t.states[states[i]]):
                continue
            if depth == 1 and not (names[-1] == "ID" and terminal_of(tok) != "ID"):
                continue
            if depth == 0 and terminal_of(tok) in ("}", "func", "TYPE", "ID"):
                continue
            first = starts[i] if depth == 1 else tok
            return (f"Only fields and methods are allowed in a class body, found {_found(first)}", first)
        return None

    def _settle(self, states: List[int]) -> int:
        """SLR only notices some errors after pending reductions; perform the unambiguous
        ones (default reductions, on a copy of the stack) so the error is reported in the most informative state."""
        states = list(states)
        for _ in range(200):                      # guard against epsilon-reduction loops
            row = [v for (s, _), v in self.t.action.items() if s == states[-1]]
            prods = {v[1] for v in row if v[0] == "reduce"}
            if len(prods) != 1:
                break
            lhs, rhs, _ = PRODUCTIONS[prods.pop()]
            if rhs:
                del states[-len(rhs):]
            states.append(self.t.goto[(states[-1], lhs)])
        return states[-1]

    def _message(self, state: int, tok: Token) -> str:
        """Prefer the recursive-descent style "Expected 'X' after <context>, found Y"."""
        expected = sorted(a for (s, a) in self.t.action if s == state)
        for p, dot in sorted(self.t.states[state]):
            lhs, rhs, _ = PRODUCTIONS[p]
            if lhs == "expr":                       # operators are always acceptable; not informative
                continue
            wanted = [rhs[dot]] if dot < len(rhs) and rhs[dot] not in NONTERMINALS else \
                sorted(self.t.follow[lhs]) if dot == len(rhs) else []
            for sym in wanted:
                if (lhs, sym) in CONTEXT:
                    return f"Expected '{sym}' {CONTEXT[(lhs, sym)]}, found {_found(tok)}"
        if {"INT", "ID", "("} <= set(expected) and "TYPE" not in expected:
            return f"Expected an expression, found {_found(tok)}"
        shown = ", ".join(expected[:8]) + (", ..." if len(expected) > 8 else "")
        return f"Unexpected {_found(tok)}; expected one of: {shown}"


_PARSER: Optional[LRParser] = None


def parse_source_lr(source: str, trace: Optional[List[str]] = None) -> Tuple[Optional[Node], List[str]]:
    """Lex + shift-reduce parse. Returns (parse_tree, errors)."""
    global _PARSER
    tokens, lex_errors = Lexer(source).tokenize()
    if lex_errors:
        return None, [str(e) for e in lex_errors]
    _PARSER = _PARSER or LRParser()
    try:
        return _PARSER.parse(tokens, trace), []
    except LRParseError as e:
        return None, [str(e)]
