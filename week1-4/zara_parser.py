"""Week 3 - Recursive descent parser for Zara.

Grammar (EBNF).  One method in `Parser` per rule.

  program      -> declaration* EOF
  declaration  -> classDecl | funcDecl | varDecl | statement
  classDecl    -> "class" ID ("extends" ID)? "{" (varDecl | funcDecl)* "}"
  funcDecl     -> "func" type? ID "(" params? ")" block        (a method inside a class)
  params       -> type ID ("," type ID)*
  varDecl      -> type ID ("=" expression)? ";"
  type         -> "int" | "float" | "string" | "array" | "stack" | ID   (ID = class name)

  statement    -> block | ifStmt | doWhile | forStmt | returnStmt | exprStmt
  block        -> "{" (varDecl | statement)* "}"
  ifStmt       -> "if" "(" expression ")" statement ("else" statement)?
  doWhile      -> "do" statement "while" "(" expression ")" ";"
  forStmt      -> "for" "(" (varDecl | exprStmt | ";") expression? ";" expression? ")" statement
  returnStmt   -> "return" expression? ";"
  exprStmt     -> expression ";"

  expression   -> assignment
  assignment   -> equality ("=" assignment)?        (target must be ID, a.b or a[i])
  equality     -> comparison ("==" comparison)*
  comparison   -> term (">" term)*
  term         -> factor ("-" factor)*
  factor       -> unary (("*" | "/") unary)*
  unary        -> "-" unary | postfix
  postfix      -> primary ( "(" args? ")" | "." ID | "[" expression "]" )*
  primary      -> INT | FLOAT | STRING | ID | "(" expression ")"
                | "[" args? "]" | "new" ID "(" args? ")"
  args         -> expression ("," expression)*

Zara only has = == * / - > as operators, so the table above is exactly that set.
The parser stops at the first syntax error and reports its line and column.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple

from zara_lexer import Lexer, Token


class ParseError(Exception):
    def __init__(self, message: str, token: Token) -> None:
        self.message, self.token = message, token
        self.line, self.col = token.line, token.col
        super().__init__(f"Syntax error at line {token.line}, col {token.col}: {message}")


@dataclass
class Node:
    kind: str
    value: Any = None
    children: List["Node"] = field(default_factory=list)
    line: int = 0

    def _label(self) -> str:
        return self.kind if self.value is None else f"{self.kind}: {self.value}"

    def _walk(self, lines: List[str], prefix: str) -> None:
        for i, child in enumerate(self.children):
            last = i == len(self.children) - 1
            lines.append(prefix + ("└── " if last else "├── ") + child._label())
            child._walk(lines, prefix + ("    " if last else "│   "))

    def pretty(self) -> str:
        lines = [self._label()]
        self._walk(lines, "")
        return "\n".join(lines)


def _found(tok: Token) -> str:
    return "end of file" if tok.kind == "EOF" else f"'{tok.value}'"


class Parser:
    def __init__(self, tokens: List[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    # ---- token helpers -----------------------------------------------------
    def peek(self, n: int = 0) -> Token:
        return self.tokens[min(self.pos + n, len(self.tokens) - 1)]

    def at_end(self) -> bool:
        return self.peek().kind == "EOF"

    def advance(self) -> Token:
        tok = self.peek()
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def check(self, *values: str) -> bool:
        return self.peek().kind != "STRING" and self.peek().value in values

    def match(self, *values: str) -> Optional[Token]:
        return self.advance() if self.check(*values) else None

    def expect(self, value: str, context: str) -> Token:
        if self.check(value):
            return self.advance()
        tok = self.peek()
        raise ParseError(f"Expected '{value}' {context}, found {_found(tok)}", tok)

    def expect_id(self, context: str) -> Token:
        if self.peek().kind == "ID":
            return self.advance()
        tok = self.peek()
        raise ParseError(f"Expected identifier {context}, found {_found(tok)}", tok)

    # ---- program / declarations --------------------------------------------
    def parse(self) -> Node:
        decls = []
        while not self.at_end():
            decls.append(self.declaration())
        return Node("Program", children=decls, line=1)

    def starts_var_decl(self) -> bool:
        t = self.peek()
        return t.kind == "TYPE" or (t.kind == "ID" and self.peek(1).kind == "ID")

    def declaration(self) -> Node:
        if self.check("class"):
            return self.class_decl()
        if self.check("func"):
            return self.func_decl("FuncDecl")
        if self.starts_var_decl():
            return self.var_decl()
        return self.statement()

    def type_spec(self, context: str) -> Token:
        t = self.peek()
        if t.kind == "TYPE" or t.kind == "ID":
            return self.advance()
        raise ParseError(f"Expected a type {context}, found {_found(t)}", t)

    def var_decl(self) -> Node:
        type_tok = self.type_spec("in declaration")
        name = self.expect_id("after type")
        children = [Node("Type", type_tok.value, line=type_tok.line)]
        if self.match("="):
            children.append(self.expression())
        self.expect(";", "after variable declaration")
        return Node("VarDecl", name.value, children, name.line)

    def class_decl(self) -> Node:
        kw = self.expect("class", "")
        name = self.expect_id("after 'class'")
        children: List[Node] = []
        if self.match("extends"):
            base = self.expect_id("after 'extends'")
            children.append(Node("Extends", base.value, line=base.line))
        self.expect("{", "to open class body")
        members = []
        while not self.check("}") and not self.at_end():
            if self.check("func"):
                members.append(self.func_decl("MethodDecl"))
            elif self.starts_var_decl():
                members.append(self.var_decl())
            else:
                t = self.peek()
                raise ParseError("Only fields and methods are allowed in a class body, "
                                 f"found {_found(t)}", t)
        self.expect("}", "to close class body")
        children.append(Node("Members", children=members, line=kw.line))
        return Node("ClassDecl", name.value, children, kw.line)

    def func_decl(self, kind: str) -> Node:
        kw = self.expect("func", "")
        children: List[Node] = []
        t = self.peek()
        if t.kind == "TYPE" or (t.kind == "ID" and self.peek(1).kind == "ID"):
            children.append(Node("ReturnType", self.advance().value, line=t.line))
        name = self.expect_id("as function name")
        self.expect("(", "after function name")
        params = []
        if not self.check(")"):
            while True:
                ptype = self.type_spec("for parameter")
                pname = self.expect_id("as parameter name")
                params.append(Node("Param", pname.value,
                                   [Node("Type", ptype.value, line=ptype.line)], pname.line))
                if not self.match(","):
                    break
        self.expect(")", "after parameters")
        children.append(Node("Params", children=params, line=kw.line))
        children.append(self.block())
        return Node(kind, name.value, children, kw.line)

    # ---- statements ----------------------------------------------------------
    def block(self) -> Node:
        open_tok = self.expect("{", "to open block")
        items = []
        while not self.check("}") and not self.at_end():
            items.append(self.var_decl() if self.starts_var_decl() else self.statement())
        self.expect("}", "to close block")
        return Node("Block", children=items, line=open_tok.line)

    def statement(self) -> Node:
        if self.check("{"):
            return self.block()
        if self.check("if"):
            return self.if_stmt()
        if self.check("do"):
            return self.do_while()
        if self.check("for"):
            return self.for_stmt()
        if self.check("return"):
            kw = self.advance()
            children = [] if self.check(";") else [self.expression()]
            self.expect(";", "after return")
            return Node("Return", children=children, line=kw.line)
        expr = self.expression()
        self.expect(";", "after expression")
        return Node("ExprStmt", children=[expr], line=expr.line)

    def if_stmt(self) -> Node:
        kw = self.expect("if", "")
        self.expect("(", "after 'if'")
        cond = self.expression()
        self.expect(")", "after if condition")
        children = [Node("Condition", children=[cond], line=cond.line),
                    Node("Then", children=[self.statement()], line=kw.line)]
        if self.match("else"):
            children.append(Node("Else", children=[self.statement()], line=kw.line))
        return Node("If", children=children, line=kw.line)

    def do_while(self) -> Node:
        kw = self.expect("do", "")
        body = self.statement()
        self.expect("while", "after do-body")
        self.expect("(", "after 'while'")
        cond = self.expression()
        self.expect(")", "after while condition")
        self.expect(";", "after do-while")
        return Node("DoWhile", children=[Node("Body", children=[body], line=kw.line),
                                         Node("Condition", children=[cond], line=cond.line)],
                    line=kw.line)

    def for_stmt(self) -> Node:
        kw = self.expect("for", "")
        self.expect("(", "after 'for'")
        if self.match(";"):
            init = Node("Empty")
        elif self.starts_var_decl():
            init = self.var_decl()                 # consumes its own ';'
        else:
            e = self.expression()
            self.expect(";", "after for-initializer")
            init = Node("ExprStmt", children=[e], line=e.line)
        cond = Node("Empty") if self.check(";") else self.expression()
        self.expect(";", "after for-condition")
        update = Node("Empty") if self.check(")") else self.expression()
        self.expect(")", "after for-clauses")
        body = self.statement()
        return Node("For", children=[Node("Init", children=[init]),
                                     Node("Condition", children=[cond]),
                                     Node("Update", children=[update]),
                                     Node("Body", children=[body])], line=kw.line)

    # ---- expressions ---------------------------------------------------------
    def expression(self) -> Node:
        return self.assignment()

    def assignment(self) -> Node:
        left = self.equality()
        if self.check("="):
            eq = self.advance()
            right = self.assignment()
            if left.kind not in ("Identifier", "Member", "Index"):
                raise ParseError("Invalid assignment target", eq)
            return Node("Assign", "=", [left, right], eq.line)
        return left

    def _binary(self, operand, ops: Tuple[str, ...]) -> Node:
        left = operand()
        while self.check(*ops):
            op = self.advance()
            left = Node("Binary", op.value, [left, operand()], op.line)
        return left

    def equality(self) -> Node:
        return self._binary(self.comparison, ("==",))

    def comparison(self) -> Node:
        return self._binary(self.term, (">",))

    def term(self) -> Node:
        return self._binary(self.factor, ("-",))

    def factor(self) -> Node:
        return self._binary(self.unary, ("*", "/"))

    def unary(self) -> Node:
        if self.check("-"):
            op = self.advance()
            return Node("Unary", "-", [self.unary()], op.line)
        return self.postfix()

    def args(self, closer: str, context: str) -> List[Node]:
        out: List[Node] = []
        if not self.check(closer):
            out.append(self.expression())
            while self.match(","):
                out.append(self.expression())
        self.expect(closer, context)
        return out

    def postfix(self) -> Node:
        node = self.primary()
        while True:
            if self.check("("):
                tok = self.advance()
                node = Node("Call", children=[node] + self.args(")", "after arguments"), line=tok.line)
            elif self.check("."):
                tok = self.advance()
                name = self.expect_id("after '.'")
                node = Node("Member", name.value, [node], tok.line)
            elif self.check("["):
                tok = self.advance()
                idx = self.expression()
                self.expect("]", "after index")
                node = Node("Index", children=[node, idx], line=tok.line)
            else:
                return node

    def primary(self) -> Node:
        t = self.peek()
        if t.kind == "INT":
            self.advance()
            return Node("Int", int(t.value), line=t.line)
        if t.kind == "FLOAT":
            self.advance()
            return Node("Float", float(t.value), line=t.line)
        if t.kind == "STRING":
            self.advance()
            return Node("String", t.value[1:-1], line=t.line)
        if t.kind == "ID":
            self.advance()
            return Node("Identifier", t.value, line=t.line)
        if self.check("("):
            self.advance()
            inner = self.expression()
            self.expect(")", "after expression")
            return inner
        if self.check("["):
            self.advance()
            return Node("ArrayLiteral", children=self.args("]", "to close array literal"), line=t.line)
        if self.check("new"):
            self.advance()
            cls = self.expect_id("after 'new'")
            self.expect("(", "after class name")
            return Node("New", cls.value, self.args(")", "after constructor arguments"), t.line)
        raise ParseError(f"Expected an expression, found {_found(t)}", t)


def parse_source(source: str) -> Tuple[Optional[Node], List[str]]:
    """Lex + parse. Returns (ast, errors); ast is None if any error occurred."""
    tokens, lex_errors = Lexer(source).tokenize()
    if lex_errors:
        return None, [str(e) for e in lex_errors]
    try:
        return Parser(tokens).parse(), []
    except ParseError as e:
        return None, [str(e)]
