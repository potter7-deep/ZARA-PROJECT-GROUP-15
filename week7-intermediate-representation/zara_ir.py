"""Week 7 - Intermediate representation: three-address code for Zara.

Pipeline:  source -> lexer -> parser -> semantic analysis (week 5)
                  -> syntax-directed translation (week 6: Convert nodes)
                  -> IRGenerator (this file)  ->  IRProgram of quadruples

Every instruction is a quadruple  Quad(op, arg1, arg2, result)  with at most one
operator and three addresses.  Operands are:

    name        a local variable or parameter          x   i#1 (a shadowing duplicate)
    @name       a global variable                      @count
    tN          a compiler temporary                   t1
    constant    Const(...) printed as 5  2.5  "text"  null

Operators (`.i` int, `.f` float, `.s` string, `.o` object reference, `.a` unknown/dynamic)

    t = mul.i a, b      sub.f  div.i  gt.f  eq.s  ...      arithmetic / comparison
    t = neg.i a         neg.f                              unary minus
    t = i2f a                                              int -> float (from a Convert node)
    x = a                                                  copy
    L1:    jmp L1    jz c, L1    jnz c, L1                 labels and jumps (jz = jump if zero)
    param a            t = call f, n      call f, n        calls: push n arguments, then call
    t = callm obj.m, n                                     method / built-in method call
    ret a    ret                                           return
    t = newarray n     t = newstack     t = new Class      allocation
    t = a[i]           arr[i] = v                          array read / write
    t = obj.f          obj.f = v                           field read / write

Layout of an IRProgram
    __main__            the top-level statements of the program
    f                   one function per `func`
    Class.m             one function per method; the first parameter is the receiver `this`
    Class.__init__      field initializers (calls the base class's __init__ first);
                        `new C()` is  t = new C ; param t ; call C.__init__, 1

Control flow
    if      c = cond ; jz c, Lelse ; then ; jmp Lend ; Lelse: ; else ; Lend:
    do      Lbody: body ; c = cond ; jnz c, Lbody
    for     init ; Lcond: c = cond ; jz c, Lend ; body ; update ; jmp Lcond ; Lend:

The code is deliberately straightforward (every assignment goes through a temp
and a copy, constants are not folded): that is what the week 8 optimizer works on.
"""
from __future__ import annotations

import _paths  # noqa: F401

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union

import ztypes as zt
from ztypes import Type
from zara_parser import Node
from zara_semantic import analyze_source
from zara_sdt import SyntaxDirectedTranslator


# ---------------------------------------------------------------------------
# Instruction representation
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Const:
    value: Any

    def __str__(self) -> str:
        v = self.value
        if v is None:
            return "null"
        if isinstance(v, str):
            return '"' + v + '"'
        return repr(v)


Operand = Union[str, Const]

BINARY_OPS = {"mul", "div", "sub", "gt", "eq"}


@dataclass
class Quad:
    op: str                          # full opcode, e.g. "mul.i", "copy", "jz", "callm"
    arg1: Optional[Operand] = None
    arg2: Optional[Operand] = None
    result: Optional[str] = None
    n: int = 0                       # number of arguments for call / callm

    def __str__(self) -> str:
        op, a, b, r = self.op, self.arg1, self.arg2, self.result
        base = op.split(".")[0]
        if op == "label":
            return f"{a}:"
        if op == "copy":
            return f"{r} = {a}"
        if op == "jmp":
            return f"jmp {a}"
        if op in ("jz", "jnz"):
            return f"{op} {a}, {b}"
        if base in BINARY_OPS:
            return f"{r} = {op} {a}, {b}"
        if base == "neg" or op == "i2f":
            return f"{r} = {op} {a}"
        if op == "param":
            return f"param {a}"
        if op == "call":
            return (f"{r} = " if r else "") + f"call {a}, {self.n}"
        if op == "callm":
            return (f"{r} = " if r else "") + f"callm {a}.{b}, {self.n}"
        if op == "ret":
            return "ret" if a is None else f"ret {a}"
        if op == "newarray":
            return f"{r} = newarray {a}"
        if op == "newstack":
            return f"{r} = newstack"
        if op == "new":
            return f"{r} = new {a}"
        if op == "aget":
            return f"{r} = {a}[{b}]"
        if op == "aset":                 # result = the array, arg1 = index, arg2 = value
            return f"{r}[{a}] = {b}"
        if op == "getfield":
            return f"{r} = {a}.{b}"
        if op == "setfield":             # result = the object, arg1 = field, arg2 = value
            return f"{r}.{a} = {b}"
        return f"{op} {a} {b} {r}"


@dataclass
class IRFunction:
    name: str
    params: List[str]
    code: List[Quad] = field(default_factory=list)

    def pretty(self) -> str:
        lines = [f"func {self.name}({', '.join(self.params)})"]
        for q in self.code:
            lines.append(str(q) if q.op == "label" else f"    {q}")
        lines.append("endfunc")
        return "\n".join(lines)


@dataclass
class IRProgram:
    functions: Dict[str, IRFunction] = field(default_factory=dict)
    classes: Dict[str, Optional[str]] = field(default_factory=dict)   # class -> base class

    def pretty(self) -> str:
        return "\n\n".join(f.pretty() for f in self.functions.values())

    def quad_table(self) -> str:
        """The code as a table of quadruples:  # | op | arg1 | arg2 | result"""
        rows = [("#", "FUNC", "OP", "ARG1", "ARG2", "RESULT")]
        for fn in self.functions.values():
            for i, q in enumerate(fn.code):
                extra = f"{q.n}" if q.op in ("call", "callm") else ""
                a2 = "" if q.arg2 is None else str(q.arg2)
                if extra:
                    a2 = f"{a2}  (n={extra})" if a2 else f"n={extra}"
                rows.append((str(i), fn.name, q.op,
                             "" if q.arg1 is None else str(q.arg1), a2, q.result or ""))
        widths = [max(len(r[i]) for r in rows) for i in range(6)]
        out = []
        for i, r in enumerate(rows):
            out.append("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
            if i == 0:
                out.append("  ".join("-" * w for w in widths))
        return "\n".join(out)

    def instruction_count(self) -> int:
        return sum(len(f.code) for f in self.functions.values())


# ---------------------------------------------------------------------------
# The generator
# ---------------------------------------------------------------------------
class _FuncContext:
    """Per-function bookkeeping: temp counter, local-variable names in use."""

    def __init__(self, fn: IRFunction, is_method: bool = False) -> None:
        self.fn = fn
        self.temps = 0
        self.used: set = set()
        self.names: Dict[int, str] = {}      # id(Symbol) -> IR name
        if is_method:
            self.used.add("this")


class IRGenerator:
    def __init__(self) -> None:
        self.prog = IRProgram()
        self.labels = 0
        self.ctx: _FuncContext = None  # type: ignore[assignment]

    # ---- public --------------------------------------------------------------------
    def generate(self, program: Node) -> IRProgram:
        main = IRFunction("__main__", [])
        self.prog.functions["__main__"] = main
        main_ctx = _FuncContext(main)
        for decl in program.children:
            if decl.kind == "ClassDecl":
                self.gen_class(decl)
            elif decl.kind == "FuncDecl":
                self.gen_function(decl, decl.value)
            else:
                self.ctx = main_ctx
                self.gen_stmt(decl)
        return self.prog

    # ---- emit helpers ------------------------------------------------------------------
    def emit(self, op: str, arg1=None, arg2=None, result=None, n: int = 0) -> Quad:
        q = Quad(op, arg1, arg2, result, n)
        self.ctx.fn.code.append(q)
        return q

    def temp(self) -> str:
        c = self.ctx
        while True:
            c.temps += 1
            name = f"t{c.temps}"
            if name not in c.used:
                c.used.add(name)
                return name

    def label(self) -> str:
        self.labels += 1
        return f"L{self.labels}"

    def place(self, label: str) -> None:
        self.emit("label", label)

    def var(self, sym) -> str:
        """IR name of a declared variable: `@x` for globals, a unique plain name for locals."""
        if sym.level == 0:
            return "@" + sym.name
        key = id(sym)
        if key not in self.ctx.names:
            name, k = sym.name, 0
            while name in self.ctx.used:
                k += 1
                name = f"{sym.name}#{k}"
            self.ctx.used.add(name)
            self.ctx.names[key] = name
        return self.ctx.names[key]

    @staticmethod
    def suffix(a: Type, b: Optional[Type] = None) -> str:
        types = [t for t in (a, b) if t is not None]
        if zt.ANY in types or zt.ERROR in types:
            return "a"
        if zt.FLOAT in types:
            return "f"
        if all(t == zt.INT for t in types):
            return "i"
        if all(t == zt.STRING for t in types):
            return "s"
        return "o"

    def default_value(self, t: Type) -> Operand:
        if t == zt.INT:
            return Const(0)
        if t == zt.FLOAT:
            return Const(0.0)
        if t == zt.STRING:
            return Const("")
        if t.kind == "array":
            r = self.temp()
            self.emit("newarray", Const(0), result=r)
            return r
        if t.kind == "stack":
            r = self.temp()
            self.emit("newstack", result=r)
            return r
        return Const(None)                   # class-typed variables start as null

    # ---- classes and functions -----------------------------------------------------------
    def gen_class(self, d: Node) -> None:
        extends = [c for c in d.children if c.kind == "Extends"]
        parent = extends[0].value if extends else None
        self.prog.classes[d.value] = parent
        members = [c for c in d.children if c.kind == "Members"][0].children

        init = IRFunction(f"{d.value}.__init__", ["this"])
        self.prog.functions[init.name] = init
        self.ctx = _FuncContext(init, is_method=True)
        if parent:
            self.emit("param", "this")
            self.emit("call", f"{parent}.__init__", n=1)
        for m in members:
            if m.kind == "VarDecl":
                value = self.gen_expr(m.children[1]) if len(m.children) > 1 \
                    else self.default_value(m.ztype)
                self.emit("setfield", m.value, value, "this")
        self.emit("ret")

        for m in members:
            if m.kind == "MethodDecl":
                self.gen_function(m, f"{d.value}.{m.value}", is_method=True)

    def gen_function(self, d: Node, name: str, is_method: bool = False) -> None:
        fn = IRFunction(name, [])
        self.prog.functions[name] = fn
        self.ctx = _FuncContext(fn, is_method)
        if is_method:
            fn.params.append("this")
        params = [c for c in d.children if c.kind == "Params"][0]
        for p in params.children:
            fn.params.append(self.var(p.symbol))
        for item in d.children[-1].children:
            self.gen_stmt(item)
        if d.sig.ret == zt.VOID:
            self.emit("ret")

    # ---- statements -------------------------------------------------------------------------
    def gen_stmt(self, n: Node) -> None:
        k = n.kind
        if k == "VarDecl":
            dst = self.var(n.symbol)
            value = self.gen_expr(n.children[1]) if len(n.children) > 1 \
                else self.default_value(n.ztype)
            self.emit("copy", value, result=dst)
        elif k == "ExprStmt":
            self.gen_expr(n.children[0])
        elif k == "Return":
            if n.children:
                self.emit("ret", self.gen_expr(n.children[0]))
            else:
                self.emit("ret")
        elif k == "Block":
            for item in n.children:
                self.gen_stmt(item)
        elif k == "If":
            cond = self.gen_expr(n.children[0].children[0])
            has_else = len(n.children) > 2
            l_else, l_end = self.label(), self.label()
            self.emit("jz", cond, l_else if has_else else l_end)
            self.gen_stmt(n.children[1].children[0])
            if has_else:
                self.emit("jmp", l_end)
                self.place(l_else)
                self.gen_stmt(n.children[2].children[0])
            self.place(l_end)
        elif k == "DoWhile":
            l_body = self.label()
            self.place(l_body)
            self.gen_stmt(n.children[0].children[0])
            cond = self.gen_expr(n.children[1].children[0])
            self.emit("jnz", cond, l_body)
        elif k == "For":
            init, cond, update, body = n.children
            l_cond, l_end = self.label(), self.label()
            if init.children[0].kind != "Empty":
                self.gen_stmt(init.children[0])
            self.place(l_cond)
            if cond.children[0].kind != "Empty":
                self.emit("jz", self.gen_expr(cond.children[0]), l_end)
            self.gen_stmt(body.children[0])
            if update.children[0].kind != "Empty":
                self.gen_expr(update.children[0])
            self.emit("jmp", l_cond)
            self.place(l_end)

    # ---- expressions: each returns the operand that holds the value -----------------------------
    def gen_expr(self, n: Node) -> Operand:
        return getattr(self, "g_" + n.kind)(n)

    def g_Int(self, n: Node) -> Operand:
        return Const(n.value)

    g_Float = g_String = g_Int

    def g_Identifier(self, n: Node) -> Operand:
        if n.binding == "field":
            t = self.temp()
            self.emit("getfield", "this", n.value, t)
            return t
        return self.var(n.symbol)

    def g_Convert(self, n: Node) -> Operand:
        v = self.gen_expr(n.children[0])
        t = self.temp()
        self.emit("i2f", v, result=t)
        return t

    def g_Unary(self, n: Node) -> Operand:
        v = self.gen_expr(n.children[0])
        t = self.temp()
        self.emit(f"neg.{self.suffix(n.children[0].ztype)}", v, result=t)
        return t

    OPS = {"*": "mul", "/": "div", "-": "sub", ">": "gt", "==": "eq"}

    def g_Binary(self, n: Node) -> Operand:
        left, right = n.children
        a = self.gen_expr(left)
        b = self.gen_expr(right)
        t = self.temp()
        self.emit(f"{self.OPS[n.value]}.{self.suffix(left.ztype, right.ztype)}", a, b, t)
        return t

    def g_Assign(self, n: Node) -> Operand:
        target, value = n.children
        if target.kind == "Identifier":
            v = self.gen_expr(value)
            if target.binding == "field":
                self.emit("setfield", target.value, v, "this")
                return v
            dst = self.var(target.symbol)
            self.emit("copy", v, result=dst)
            return dst
        if target.kind == "Member":
            obj = self.gen_expr(target.children[0])
            v = self.gen_expr(value)
            self.emit("setfield", target.value, v, obj)
            return v
        base = self.gen_expr(target.children[0])          # Index
        idx = self.gen_expr(target.children[1])
        v = self.gen_expr(value)
        self.emit("aset", idx, v, base)
        return v

    def g_Index(self, n: Node) -> Operand:
        base = self.gen_expr(n.children[0])
        idx = self.gen_expr(n.children[1])
        t = self.temp()
        self.emit("aget", base, idx, t)
        return t

    def g_Member(self, n: Node) -> Operand:
        obj = self.gen_expr(n.children[0])
        t = self.temp()
        self.emit("getfield", obj, n.value, t)
        return t

    def g_New(self, n: Node) -> Operand:
        t = self.temp()
        self.emit("new", n.value, result=t)
        self.emit("param", t)
        self.emit("call", f"{n.value}.__init__", n=1)
        return t

    def g_ArrayLiteral(self, n: Node) -> Operand:
        t = self.temp()
        self.emit("newarray", Const(len(n.children)), result=t)
        for i, item in enumerate(n.children):
            v = self.gen_expr(item)
            self.emit("aset", Const(i), v, t)
        return t

    def g_Call(self, n: Node) -> Operand:
        callee, args = n.children[0], n.children[1:]
        obj: Optional[Operand] = None
        if n.call_kind in ("method", "builtin"):
            obj = "this" if getattr(n, "implicit_this", False) else self.gen_expr(callee.children[0])
        values = [self.gen_expr(a) for a in args]          # evaluate all arguments first
        for v in values:
            self.emit("param", v)
        result = None if n.sig.ret == zt.VOID else self.temp()
        if n.call_kind == "function":
            self.emit("call", callee.value, result=result, n=len(values))
        else:
            self.emit("callm", obj, callee.value, result, len(values))
        return result if result is not None else Const(None)


# ---------------------------------------------------------------------------
def compile_to_ir(source: str):
    """Full front-end + IR generation.  Returns (IRProgram or None, errors)."""
    ast, errors, _ = analyze_source(source)
    if ast is None or errors:
        return None, errors
    SyntaxDirectedTranslator().translate(ast)
    return IRGenerator().generate(ast), []
