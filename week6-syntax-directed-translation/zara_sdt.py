"""Week 6 - Syntax-directed translation for Zara.

A syntax-directed definition (SDD) attaches *attributes* to grammar symbols and
*semantic rules* to productions.  This module implements the SDD below as a
translator that runs over the type-annotated AST from Week 5.  The AST is the
(already built) parse tree, so evaluating the rules == walking it.

Attributes
    E.type      synthesized   the Type of the expression         (copied from Week 5)
    E.val       synthesized   compile-time constant value, or None if not constant
    E.postfix   synthesized   the expression in postfix (reverse Polish) notation
    E.expected  INHERITED     the type the context needs (declared type of a variable,
                              target of an assignment, parameter type, return type)

The inherited attribute `expected` is what drives *type conversion*: when an int
expression appears where a float is expected (or an int operand meets a float
operand), the translator wraps it in a Convert node, `Convert: float`.  Week 7
turns that node into an `i2f` instruction.

The semantic rules (see also `SDD_TABLE` / `python sdt_main.py --sdd`)

    production                      semantic rules
    ------------------------------  ----------------------------------------------------
    E -> INT | FLOAT | STRING       E.val = literal value;  E.postfix = literal
    E -> ID                         E.val = None;           E.postfix = ID.name
    E -> E1 op E2                   if E1.type != E2.type (int vs float): convert the int side
                                    E.val = E1.val op E2.val (when both constant)
                                    E.postfix = E1.postfix E2.postfix op
    E -> - E1                       E.val = -E1.val;        E.postfix = E1.postfix neg
    E -> T = E1                     E1.expected = T.type;   E.postfix = T.postfix E1.postfix =
    E -> E1 ( A )                   Ai.expected = type of parameter i;  postfix ... call/n
    E -> E1 [ E2 ]                  E.postfix = E1.postfix E2.postfix []
    E -> E1 . ID                    E.postfix = E1.postfix .ID
    E -> new ID ( )                 E.postfix = new ID/0
    E -> [ E1 , ... , En ]          Ei.expected = element type;  E.postfix = ... array/n
    D -> T ID = E                   E.expected = T.type;    D.postfix = ID E.postfix init:T
    S -> return E                   E.expected = return type of the enclosing function

`/` on two ints truncates toward zero (so 7 / 2 = 3 and -7 / 2 = -3); a constant
division by zero is simply left unfolded (val = None).

Usage:
    ast, errors, _ = analyze_source(text)           # Week 5
    translator = SyntaxDirectedTranslator()
    translator.translate(ast)                       # inserts Convert nodes, sets .val / .postfix
    print("\\n".join(translator.lines))              # postfix listing of the whole program
"""
from __future__ import annotations

import _paths  # noqa: F401

from typing import Any, List, Optional, Tuple

import ztypes as zt
from ztypes import Type
from zara_parser import Node
from zara_semantic import analyze_source

SDD_TABLE: List[Tuple[str, str]] = [
    ("E -> INT | FLOAT | STRING", "E.val = literal;  E.postfix = literal"),
    ("E -> ID", "E.val = none;  E.postfix = name"),
    ("E -> E1 (* | / | -) E2", "convert int side if types differ;  E.val = E1.val op E2.val;  "
                               "E.postfix = E1.postfix E2.postfix op"),
    ("E -> E1 (> | ==) E2", "convert int side if types differ;  E.type = int;  E.val = 1 or 0;  "
                            "E.postfix = E1.postfix E2.postfix op"),
    ("E -> - E1", "E.val = -E1.val;  E.postfix = E1.postfix neg"),
    ("E -> T = E1", "E1.expected = T.type (inherited);  E.postfix = T.postfix E1.postfix ="),
    ("E -> E1 ( A1 .. An )", "Ai.expected = param type i (inherited);  E.postfix = E1.postfix A1.postfix .. call/n"),
    ("E -> E1 [ E2 ]", "E.postfix = E1.postfix E2.postfix []"),
    ("E -> E1 . ID", "E.postfix = E1.postfix .ID"),
    ("E -> new ID ( )", "E.postfix = new ID/0"),
    ("E -> [ E1 .. En ]", "Ei.expected = element type (inherited);  E.postfix = E1.postfix .. array/n"),
    ("D -> T ID = E", "E.expected = T.type (inherited);  D.postfix = ID E.postfix init:T"),
    ("S -> return E", "E.expected = enclosing function's return type (inherited)"),
    ("conversion", "if E.type = int and E.expected = float:  E' = Convert(E), E'.postfix = E.postfix i2f"),
]


def sdd_table() -> str:
    width = max(len(p) for p, _ in SDD_TABLE)
    lines = [f"{'PRODUCTION'.ljust(width)}  SEMANTIC RULES", f"{'-' * width}  {'-' * 40}"]
    lines += [f"{p.ljust(width)}  {r}" for p, r in SDD_TABLE]
    return "\n".join(lines)


def fold(op: str, a: Any, b: Any) -> Optional[Any]:
    """Evaluate `a op b` at compile time (None if it cannot be done)."""
    if op == "*":
        return a * b
    if op == "-":
        return a - b
    if op == "/":
        if b == 0:
            return None
        if isinstance(a, int) and isinstance(b, int):
            q = abs(a) // abs(b)
            return q if (a < 0) == (b < 0) else -q
        return a / b
    if op == ">":
        return int(a > b)
    if op == "==":
        return 1 if a == b else 0
    return None


class SyntaxDirectedTranslator:
    def __init__(self) -> None:
        self.lines: List[str] = []
        self._depth = 0
        self._ret_type: Optional[Type] = None

    # ---- public ------------------------------------------------------------------
    def translate(self, program: Node) -> Node:
        """Apply the SDD to a Week-5-annotated program (modifies it in place)."""
        self.lines = []
        for decl in program.children:
            self.decl(decl)
        return program

    def emit(self, text: str) -> None:
        self.lines.append("  " * self._depth + text)

    # =========================================================================
    # Expressions
    # =========================================================================
    def expr(self, node: Node, expected: Optional[Type] = None) -> Node:
        """Translate an expression; `expected` is the inherited attribute."""
        handler = getattr(self, "e_" + node.kind)
        node = handler(node)
        return self.coerce(node, expected)

    def coerce(self, node: Node, expected: Optional[Type]) -> Node:
        if expected == zt.FLOAT and getattr(node, "ztype", None) == zt.INT:
            conv = Node("Convert", "float", [node], node.line)
            conv.ztype = zt.FLOAT
            conv.val = float(node.val) if node.val is not None else None
            conv.postfix = f"{node.postfix} i2f"
            return conv
        return node

    def e_Int(self, n: Node) -> Node:
        n.val, n.postfix = n.value, str(n.value)
        return n

    def e_Float(self, n: Node) -> Node:
        n.val, n.postfix = n.value, repr(n.value)
        return n

    def e_String(self, n: Node) -> Node:
        n.val, n.postfix = n.value, f'"{n.value}"'
        return n

    def e_Identifier(self, n: Node) -> Node:
        n.val, n.postfix = None, n.value
        return n

    def e_Unary(self, n: Node) -> Node:
        child = n.children[0] = self.expr(n.children[0])
        n.val = -child.val if child.val is not None else None
        n.postfix = f"{child.postfix} neg"
        return n

    def e_Binary(self, n: Node) -> Node:
        left, right = n.children
        left, right = self.expr(left), self.expr(right)
        lt, rt = left.ztype, right.ztype
        if zt.is_numeric(lt) and zt.is_numeric(rt) and lt != rt:      # mixed int / float
            left, right = self.coerce(left, zt.FLOAT), self.coerce(right, zt.FLOAT)
        n.children = [left, right]
        n.val = fold(n.value, left.val, right.val) \
            if left.val is not None and right.val is not None else None
        n.postfix = f"{left.postfix} {right.postfix} {n.value}"
        return n

    def e_Assign(self, n: Node) -> Node:
        target = self.expr(n.children[0])
        value = self.expr(n.children[1], expected=target.ztype)       # inherited attribute
        n.children = [target, value]
        n.val = None
        n.postfix = f"{target.postfix} {value.postfix} ="
        return n

    def e_Index(self, n: Node) -> Node:
        base, index = self.expr(n.children[0]), self.expr(n.children[1])
        n.children = [base, index]
        n.val, n.postfix = None, f"{base.postfix} {index.postfix} []"
        return n

    def e_Member(self, n: Node) -> Node:
        obj = n.children[0] = self.expr(n.children[0])
        n.val, n.postfix = None, f"{obj.postfix} .{n.value}"
        return n

    def e_Call(self, n: Node) -> Node:
        callee = self.expr(n.children[0])
        params = getattr(n, "param_types", [])
        args = [self.expr(a, expected=params[i] if i < len(params) else None)
                for i, a in enumerate(n.children[1:])]
        n.children = [callee] + args
        n.val = None
        n.postfix = " ".join([callee.postfix] + [a.postfix for a in args] + [f"call/{len(args)}"])
        return n

    def e_New(self, n: Node) -> Node:
        n.val, n.postfix = None, f"new {n.value}/{len(n.children)}"
        return n

    def e_ArrayLiteral(self, n: Node) -> Node:
        elem = n.ztype.elem if n.ztype.elem is not None else None
        items = [self.expr(c, expected=elem) for c in n.children]
        n.children = items
        n.val = None
        n.postfix = " ".join([i.postfix for i in items] + [f"array/{len(items)}"])
        return n

    # =========================================================================
    # Declarations and statements (produce the postfix listing)
    # =========================================================================
    def decl(self, d: Node) -> None:
        if d.kind == "ClassDecl":
            self.class_decl(d)
        elif d.kind == "FuncDecl":
            self.function(d)
        else:
            self.stmt(d)

    def class_decl(self, d: Node) -> None:
        extends = [c for c in d.children if c.kind == "Extends"]
        self.emit(f"class {d.value}" + (f" extends {extends[0].value}" if extends else ""))
        self._depth += 1
        for m in [c for c in d.children if c.kind == "Members"][0].children:
            if m.kind == "VarDecl":
                self.stmt(m)
            else:
                self.function(m)
        self._depth -= 1
        self.emit("endclass")

    def function(self, d: Node) -> None:
        sig = d.sig
        params = ", ".join(f"{t} {n}" for t, n in sig.params)
        self.emit(f"func {d.value}({params}) -> {sig.ret}")
        saved, self._ret_type = self._ret_type, sig.ret
        self._depth += 1
        for item in d.children[-1].children:
            self.stmt(item)
        self._depth -= 1
        self._ret_type = saved
        self.emit("endfunc")

    def stmt(self, n: Node) -> None:
        k = n.kind
        if k == "VarDecl":
            if len(n.children) > 1:
                init = n.children[1] = self.expr(n.children[1], expected=n.ztype)
                n.postfix = f"{n.value} {init.postfix} init:{n.ztype}"
            else:
                n.postfix = f"{n.value} decl:{n.ztype}"
            self.emit(n.postfix)
        elif k == "ExprStmt":
            e = n.children[0] = self.expr(n.children[0])
            self.emit(e.postfix)
        elif k == "Return":
            if n.children:
                e = n.children[0] = self.expr(n.children[0], expected=self._ret_type)
                self.emit(f"{e.postfix} return")
            else:
                self.emit("return")
        elif k == "Block":
            self.emit("{")
            self._depth += 1
            for item in n.children:
                self.stmt(item)
            self._depth -= 1
            self.emit("}")
        elif k == "If":
            cond = self.expr(n.children[0].children[0])
            n.children[0].children[0] = cond
            self.emit(f"{cond.postfix} if")
            self.branch(n.children[1].children[0])
            if len(n.children) > 2:
                self.emit("else")
                self.branch(n.children[2].children[0])
            self.emit("endif")
        elif k == "DoWhile":
            self.emit("do")
            self.branch(n.children[0].children[0])
            cond = self.expr(n.children[1].children[0])
            n.children[1].children[0] = cond
            self.emit(f"{cond.postfix} while")
        elif k == "For":
            init, cond, update, body = n.children
            self.emit("for")
            self._depth += 1
            if init.children[0].kind != "Empty":
                self.stmt(init.children[0])
            if cond.children[0].kind != "Empty":
                cond.children[0] = self.expr(cond.children[0])
                self.emit(f"{cond.children[0].postfix} test")
            if update.children[0].kind != "Empty":
                update.children[0] = self.expr(update.children[0])
                self.emit(f"{update.children[0].postfix} update")
            self._depth -= 1
            self.branch(body.children[0])
            self.emit("endfor")

    def branch(self, n: Node) -> None:
        self._depth += 1
        self.stmt(n)
        self._depth -= 1


# ---------------------------------------------------------------------------
# Helpers for the CLI / tests
# ---------------------------------------------------------------------------
def annotated_tree(node: Node, prefix: str = "", last: bool = True, root: bool = True,
                   out: Optional[List[str]] = None) -> str:
    """Parse tree with the synthesized attributes shown:  Kind: value  [type=.., val=..]"""
    out = [] if out is None else out
    label = node.kind if node.value is None else f"{node.kind}: {node.value}"
    attrs = []
    if getattr(node, "ztype", None) is not None:
        attrs.append(f"type={node.ztype}")
    if getattr(node, "val", None) is not None:
        attrs.append(f"val={node.val!r}")
    if attrs:
        label += "   [" + ", ".join(attrs) + "]"
    if root:
        out.append(label)
        child_prefix = ""
    else:
        out.append(prefix + ("└── " if last else "├── ") + label)
        child_prefix = prefix + ("    " if last else "│   ")
    for i, c in enumerate(node.children):
        annotated_tree(c, child_prefix, i == len(node.children) - 1, False, out)
    return "\n".join(out)


def translate_source(source: str):
    """Lex + parse + analyze + translate.  Returns (ast, translator, errors)."""
    ast, errors, _ = analyze_source(source)
    if ast is None or errors:
        return None, None, errors
    translator = SyntaxDirectedTranslator()
    translator.translate(ast)
    return ast, translator, []
