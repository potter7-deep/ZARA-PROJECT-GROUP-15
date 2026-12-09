"""Week 5 - Semantic analysis for Zara.

Walks the AST produced by the Week 3 parser and checks everything the grammar
cannot express.  It uses the Week 1 `SymbolTable` for scoping (declaration,
redeclaration, shadowing, lookup) and `ztypes.py` for the type rules.

What is checked
    declarations   redeclaration in the same scope, unknown types, unknown base classes
    names          use of undeclared variables / functions / classes / fields / methods
    expressions    operand types for * / - > ==, unary minus, indexing, `new`
    assignments    target and value types (int widens to float, float never narrows)
    calls          argument count and argument types (functions, methods, built-ins)
    conditions     if / for / do-while conditions must be numeric
    returns        value / no value vs the declared return type, missing return paths
    other          constant division by zero, `return` outside a function

Errors are collected (not raised): after an error the offending expression gets
the special type ERROR, which is compatible with everything, so one mistake does
not trigger a chain of follow-up messages.

Annotations left on the AST for the later phases (weeks 6 and 7)
    every expression node   .ztype        its Type
    Identifier              .binding      "global" | "local" | "field",  .symbol (not for fields)
    VarDecl / Param         .symbol       the Symbol-table entry,  VarDecl also .ztype
    FuncDecl / MethodDecl   .sig          FuncSig (parameter types, return type)
    Call                    .call_kind    "function" | "method" | "builtin"
                            .sig          the FuncSig that was matched
                            .param_types  types the arguments must convert to
                            .implicit_this  True for `speak()` called inside a class
    Member                  .member_kind  "field"
"""
from __future__ import annotations

import _paths  # noqa: F401  (makes the weeks 1-4 modules importable)

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import ztypes as zt
from ztypes import Type
from zara_parser import Node, parse_source
from zara_symbols import SymbolTable, SymbolTableError


# ---------------------------------------------------------------------------
# Result / bookkeeping types
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SemanticError:
    message: str
    line: int

    def __str__(self) -> str:
        return f"Semantic error at line {self.line}: {self.message}"


@dataclass
class FuncSig:
    """Signature of a function or method."""
    name: str
    params: List[Tuple[Type, str]]          # [(type, name)]
    ret: Type
    line: int = 0
    owner: Optional[str] = None             # class name for methods

    def param_types(self) -> List[Type]:
        return [t for t, _ in self.params]

    def __str__(self) -> str:
        args = ", ".join(f"{t} {n}" for t, n in self.params)
        return f"{self.name}({args}) -> {self.ret}"


@dataclass
class ClassInfo:
    name: str
    parent: Optional[str] = None
    fields: Dict[str, Type] = field(default_factory=dict)
    methods: Dict[str, FuncSig] = field(default_factory=dict)
    line: int = 0


def annotate(node: Node, **attrs: Any) -> Node:
    for key, val in attrs.items():
        setattr(node, key, val)
    return node


def type_string(t: Type) -> str:
    """The string the Week 1 SymbolTable uses for a type."""
    if t.kind in ("int", "float", "string", "array", "stack", "void"):
        return t.kind
    if t.kind == "class":
        return t.name or "int"
    return "int"                            # ERROR / ANY: any legal type will do, ztype carries the truth


def always_returns(node: Node) -> bool:
    """True if every execution path through this statement reaches a `return`."""
    if node.kind == "Return":
        return True
    if node.kind == "Block":
        return any(always_returns(c) for c in node.children)
    if node.kind == "If":
        if len(node.children) < 3:
            return False
        return always_returns(node.children[1].children[0]) and \
            always_returns(node.children[2].children[0])
    if node.kind == "DoWhile":              # the body runs at least once
        return always_returns(node.children[0].children[0])
    if node.kind == "For":                  # `for (;;)` has no condition: it never falls through
        return node.children[1].children[0].kind == "Empty"
    return False


# ---------------------------------------------------------------------------
# The analyzer
# ---------------------------------------------------------------------------
class SemanticAnalyzer:
    def __init__(self) -> None:
        self.st = SymbolTable()
        self.errors: List[SemanticError] = []
        self.classes: Dict[str, ClassInfo] = {}
        self.funcs: Dict[str, FuncSig] = {}
        self._sigs: Dict[int, FuncSig] = {}          # id(FuncDecl/MethodDecl node) -> its signature
        self._class_of: Dict[int, ClassInfo] = {}    # id(ClassDecl node) -> its info
        self._field_type: Dict[int, Type] = {}       # id(field VarDecl node) -> declared type
        self.current_func: Optional[FuncSig] = None
        self.current_class: Optional[ClassInfo] = None

    # ---- public API ----------------------------------------------------------
    def analyze(self, program: Node) -> List[SemanticError]:
        self.collect(program)                         # pass 1: classes, members, function signatures
        for decl in program.children:                 # pass 2: bodies and statements
            self.check_decl(decl)
        self.errors.sort(key=lambda e: e.line)        # stable: keeps discovery order within a line
        return self.errors

    def symbol_report(self) -> str:
        """Table of every symbol with its full Zara type (array<int>, class names, ...)."""
        rows = [("NAME", "KIND", "TYPE", "SCOPE", "LINE")]
        for s in self.st.all_symbols():
            t = getattr(s, "ztype", None)
            if s.kind in ("function", "method") and hasattr(s, "sig"):
                shown = str(s.sig)
            else:
                shown = str(t) if t is not None else s.type
            rows.append((s.name, s.kind, shown, s.scope, "" if s.line is None else str(s.line)))
        widths = [max(len(r[i]) for r in rows) for i in range(5)]
        out = []
        for i, r in enumerate(rows):
            out.append("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
            if i == 0:
                out.append("  ".join("-" * w for w in widths))
        return "\n".join(out)

    # ---- errors / symbol helpers ---------------------------------------------
    def error(self, message: str, line: int) -> None:
        self.errors.append(SemanticError(message, line))

    def declare(self, name: str, t: Type, kind: str, line: int,
                params: Optional[list] = None, parent: Optional[str] = None):
        try:
            sym = self.st.add(name, type_string(t), kind=kind, line=line,
                              params=params, parent=parent)
        except SymbolTableError as exc:
            self.error(str(exc), line)
            return None
        sym.ztype = t
        return sym

    # ---- class helpers -------------------------------------------------------
    def class_chain(self, name: Optional[str]) -> List[ClassInfo]:
        chain: List[ClassInfo] = []
        while name is not None and name in self.classes:
            chain.append(self.classes[name])
            name = self.classes[name].parent
        return chain

    def find_field(self, cls: str, name: str) -> Optional[Type]:
        for info in self.class_chain(cls):
            if name in info.fields:
                return info.fields[name]
        return None

    def find_method(self, cls: str, name: str) -> Optional[FuncSig]:
        for info in self.class_chain(cls):
            if name in info.methods:
                return info.methods[name]
        return None

    def is_subclass(self, sub: str, base: str) -> bool:
        return any(info.name == base for info in self.class_chain(sub))

    def assignable(self, target: Type, value: Type) -> bool:
        return zt.is_assignable(target, value, self.is_subclass)

    # ---- type resolution -----------------------------------------------------
    def resolve(self, name: str, line: int, allow_void: bool = False) -> Type:
        if name in zt.PRIMITIVES:
            return zt.PRIMITIVES[name]
        if name in self.classes:
            return zt.class_type(name)
        if name == "void":
            if allow_void:
                return zt.VOID
            self.error("'void' can only be used as a function return type", line)
            return zt.ERROR
        self.error(f"Unknown type '{name}'", line)
        return zt.ERROR

    # =========================================================================
    # Pass 1 - collect classes, members and function signatures
    # =========================================================================
    def collect(self, program: Node) -> None:
        for d in program.children:
            if d.kind == "ClassDecl":
                self._collect_class_header(d)
        for d in program.children:
            if d.kind == "ClassDecl":
                self._collect_class_members(d)
            elif d.kind == "FuncDecl":
                sig = self._make_sig(d, owner=None)
                self._sigs[id(d)] = sig
                if self.declare(sig.name, sig.ret, "function", d.line,
                                params=[(type_string(t), n) for t, n in sig.params]):
                    self.funcs[sig.name] = sig
                    self.st.search(sig.name).sig = sig

    def _collect_class_header(self, d: Node) -> None:
        parent = None
        for c in d.children:
            if c.kind == "Extends":
                parent = c.value
                if parent not in self.classes:
                    self.error(f"Base class '{parent}' is not declared "
                               "(a base class must appear before its subclasses)", c.line)
                    parent = None
        info = ClassInfo(d.value, parent, line=d.line)
        self._class_of[id(d)] = info
        if self.declare(d.value, zt.class_type(d.value), "class", d.line, parent=parent):
            self.classes[d.value] = info

    def _collect_class_members(self, d: Node) -> None:
        info = self._class_of[id(d)]
        members = [c for c in d.children if c.kind == "Members"][0]
        for m in members.children:
            if m.kind == "VarDecl":
                ft = self.resolve(m.children[0].value, m.children[0].line)
                self._field_type[id(m)] = ft
                info.fields.setdefault(m.value, ft)
            elif m.kind == "MethodDecl":
                sig = self._make_sig(m, owner=info.name)
                self._sigs[id(m)] = sig
                info.methods.setdefault(m.value, sig)

    def _make_sig(self, d: Node, owner: Optional[str]) -> FuncSig:
        ret = zt.VOID
        params: List[Tuple[Type, str]] = []
        for c in d.children:
            if c.kind == "ReturnType":
                ret = self.resolve(c.value, c.line, allow_void=True)
            elif c.kind == "Params":
                for p in c.children:
                    ptype = self.resolve(p.children[0].value, p.children[0].line)
                    params.append((ptype, p.value))
        return FuncSig(d.value, params, ret, d.line, owner)

    # =========================================================================
    # Pass 2 - declarations and statements
    # =========================================================================
    def check_decl(self, d: Node) -> None:
        if d.kind == "ClassDecl":
            self.check_class(d)
        elif d.kind == "FuncDecl":
            self.check_function(d)
        else:
            self.check_stmt(d)

    def check_class(self, d: Node) -> None:
        info = self._class_of[id(d)]
        members = [c for c in d.children if c.kind == "Members"][0].children
        saved = self.current_class
        self.current_class = info
        self.st.enter_scope(info.name)
        # sweep 1: declare fields (checking their initializers) and method symbols
        for m in members:
            if m.kind == "VarDecl":
                self.check_var_decl(m, declared=self._field_type[id(m)], is_field=True)
            else:
                sig = self._sigs[id(m)]
                sym = self.declare(sig.name, sig.ret, "method", m.line,
                                   params=[(type_string(t), n) for t, n in sig.params])
                if sym is not None:
                    sym.sig = sig
        # sweep 2: method bodies
        for m in members:
            if m.kind == "MethodDecl":
                self.check_function(m)
        self.st.exit_scope()
        self.current_class = saved

    def check_function(self, d: Node) -> None:
        sig = self._sigs[id(d)]
        annotate(d, sig=sig)
        label = f"{sig.owner}.{sig.name}" if sig.owner else sig.name
        saved = self.current_func
        self.current_func = sig
        self.st.enter_scope(label)
        params = [c for c in d.children if c.kind == "Params"][0]
        for p, (ptype, pname) in zip(params.children, sig.params):
            annotate(p, symbol=self.declare(pname, ptype, "parameter", p.line), ztype=ptype)
        body = d.children[-1]
        for item in body.children:                      # same scope as the parameters
            self.check_stmt(item)
        if sig.ret not in (zt.VOID, zt.ERROR) and not always_returns(body):
            self.error(f"Function '{sig.name}' must return a value of type {sig.ret} "
                       "on every path", d.line)
        self.st.exit_scope()
        self.current_func = saved

    # ---- statements ------------------------------------------------------------
    def check_stmt(self, n: Node) -> None:
        kind = n.kind
        if kind == "VarDecl":
            self.check_var_decl(n)
        elif kind == "ExprStmt":
            self.expr(n.children[0])
        elif kind == "Return":
            self.check_return(n)
        elif kind == "Block":
            self.st.enter_scope("block")
            for item in n.children:
                self.check_stmt(item)
            self.st.exit_scope()
        elif kind == "If":
            self.condition(n.children[0].children[0])
            for branch in n.children[1:]:
                self.check_stmt(branch.children[0])
        elif kind == "DoWhile":
            self.check_stmt(n.children[0].children[0])
            self.condition(n.children[1].children[0])
        elif kind == "For":
            init, cond, update, body = n.children
            self.st.enter_scope("for")
            if init.children[0].kind != "Empty":
                self.check_stmt(init.children[0])
            if cond.children[0].kind != "Empty":
                self.condition(cond.children[0])
            if update.children[0].kind != "Empty":
                self.expr(update.children[0])
            self.check_stmt(body.children[0])
            self.st.exit_scope()
        elif kind in ("ClassDecl", "FuncDecl"):
            self.error("Classes and functions can only be declared at the top level", n.line)
        # "Empty" and anything else: nothing to check

    def check_var_decl(self, n: Node, declared: Optional[Type] = None,
                       is_field: bool = False) -> None:
        type_node = n.children[0]
        if declared is None:
            declared = self.resolve(type_node.value, type_node.line)
        t = declared
        if len(n.children) > 1:                         # initializer is checked BEFORE the name exists
            vt = self.expr(n.children[1])
            if t.kind in ("array", "stack") and t.elem == zt.ANY and vt.kind == t.kind:
                t = vt                                  # `array a = [1, 2]` -> array<int>
            elif not self.assignable(t, vt):
                self.error(f"Cannot initialise '{n.value}' of type {t} "
                           f"with a value of type {vt}", n.line)
        sym = self.declare(n.value, t, "variable", n.line)
        if sym is not None and is_field:
            sym.is_field = True
        annotate(n, symbol=sym, ztype=t)

    def check_return(self, n: Node) -> None:
        fn = self.current_func
        vt = self.expr(n.children[0]) if n.children else None
        if fn is None:
            self.error("'return' outside of a function", n.line)
        elif vt is not None:
            if fn.ret == zt.VOID:
                self.error(f"Function '{fn.name}' is void and cannot return a value", n.line)
            elif not self.assignable(fn.ret, vt):
                self.error(f"Function '{fn.name}' returns {fn.ret} but the "
                           f"returned value has type {vt}", n.line)
        elif fn.ret not in (zt.VOID, zt.ERROR):
            self.error(f"Function '{fn.name}' must return a value of type {fn.ret}", n.line)

    def condition(self, e: Node) -> None:
        t = self.expr(e)
        if not zt.is_numeric_or_any(t):
            self.error(f"Condition must be numeric (an int such as a comparison), found {t}", e.line)

    # =========================================================================
    # Expressions: each returns the Type and stores it on the node as .ztype
    # =========================================================================
    def expr(self, n: Node) -> Type:
        handler = getattr(self, "x_" + n.kind, None)
        t = handler(n) if handler else zt.ERROR
        annotate(n, ztype=t)
        return t

    def x_Int(self, n: Node) -> Type:
        return zt.INT

    def x_Float(self, n: Node) -> Type:
        return zt.FLOAT

    def x_String(self, n: Node) -> Type:
        return zt.STRING

    def x_Identifier(self, n: Node) -> Type:
        name = n.value
        sym = self.st.search(name)
        cls = self.current_class
        # an inherited field beats a global of the same name (own fields are in the class scope)
        if (sym is None or sym.level == 0) and cls is not None:
            ft = self.find_field(cls.name, name)
            if ft is not None:
                annotate(n, binding="field")
                return ft
        if sym is None:
            self.error(f"'{name}' is not declared", n.line)
            return zt.ERROR
        if sym.kind in ("function", "method", "class"):
            hint = "; call it with ()" if sym.kind != "class" else "; use `new`"
            self.error(f"'{name}' is a {sym.kind}, not a variable{hint}", n.line)
            return zt.ERROR
        if getattr(sym, "is_field", False):
            annotate(n, binding="field")
        else:
            annotate(n, binding="global" if sym.level == 0 else "local", symbol=sym)
        return getattr(sym, "ztype", zt.ERROR)

    def x_ArrayLiteral(self, n: Node) -> Type:
        types = [self.expr(c) for c in n.children]
        if zt.ERROR in types:
            return zt.array_of(zt.ERROR)
        elem = zt.unify(types, self.is_subclass)
        if elem is None:
            self.error("Array elements must all have the same type, found "
                       + ", ".join(str(t) for t in types), n.line)
            return zt.array_of(zt.ERROR)
        return zt.array_of(elem)

    def x_Unary(self, n: Node) -> Type:
        t = self.expr(n.children[0])
        if not zt.is_numeric_or_any(t):
            self.error(f"Unary '-' needs a numeric operand, found {t}", n.line)
            return zt.ERROR
        return t

    def x_Binary(self, n: Node) -> Type:
        op = n.value
        lt, rt = self.expr(n.children[0]), self.expr(n.children[1])
        if zt.ERROR in (lt, rt):
            return zt.INT if op in (">", "==") else zt.ERROR
        both_numeric = zt.is_numeric_or_any(lt) and zt.is_numeric_or_any(rt)
        if op in ("*", "/", "-"):
            if not both_numeric:
                self.error(f"Operator '{op}' needs numeric operands, found {lt} and {rt}", n.line)
                return zt.ERROR
            if op == "/" and n.children[1].kind in ("Int", "Float") and n.children[1].value == 0:
                self.error("Division by zero", n.line)
            return zt.common_numeric(lt, rt)
        if op == ">":
            if not both_numeric:
                self.error(f"Operator '>' needs numeric operands, found {lt} and {rt}", n.line)
            return zt.INT
        # "=="
        comparable = (both_numeric or lt == rt or zt.ANY in (lt, rt)
                      or (zt.is_class(lt) and zt.is_class(rt)
                          and (self.is_subclass(lt.name, rt.name) or self.is_subclass(rt.name, lt.name))))
        if not comparable or zt.VOID in (lt, rt):
            self.error(f"Cannot compare {lt} with {rt}", n.line)
        return zt.INT

    def x_Assign(self, n: Node) -> Type:
        target, value = n.children
        tt = self.expr(target)
        vt = self.expr(value)
        if not self.assignable(tt, vt):
            self.error(f"Cannot assign a value of type {vt} to a target of type {tt}", n.line)
        return tt

    def x_Index(self, n: Node) -> Type:
        bt, it = self.expr(n.children[0]), self.expr(n.children[1])
        if bt == zt.ERROR:
            return zt.ERROR
        if not zt.is_array(bt):
            self.error(f"Cannot index a value of type {bt} (only arrays can be indexed)", n.line)
            return zt.ERROR
        if it not in (zt.INT, zt.ANY, zt.ERROR):
            self.error(f"Array index must be int, found {it}", n.line)
        return bt.elem if bt.elem is not None else zt.ANY

    def x_Member(self, n: Node) -> Type:
        obj = self.expr(n.children[0])
        if obj == zt.ERROR:
            return zt.ERROR
        if not zt.is_class(obj):
            self.error(f"Type {obj} has no field '{n.value}'", n.line)
            return zt.ERROR
        ft = self.find_field(obj.name, n.value)
        if ft is not None:
            annotate(n, member_kind="field")
            return ft
        if self.find_method(obj.name, n.value):
            self.error(f"'{n.value}' is a method of {obj.name}; call it with ()", n.line)
        else:
            self.error(f"Class '{obj.name}' has no field '{n.value}'", n.line)
        return zt.ERROR

    def x_New(self, n: Node) -> Type:
        for arg in n.children:
            self.expr(arg)
        if n.value not in self.classes:
            self.error(f"Cannot create an object of unknown class '{n.value}'", n.line)
            return zt.ERROR
        if n.children:
            self.error(f"Class '{n.value}' has no constructor parameters: "
                       "use `new " + n.value + "()`", n.line)
        return zt.class_type(n.value)

    def x_Call(self, n: Node) -> Type:
        callee, args = n.children[0], n.children[1:]
        arg_types = [self.expr(a) for a in args]
        sig: Optional[FuncSig] = None
        shown = "?"

        if callee.kind == "Identifier":
            name = shown = callee.value
            method = self.find_method(self.current_class.name, name) if self.current_class else None
            sym = self.st.search(name)
            if method is not None:
                sig = method
                annotate(n, call_kind="method", implicit_this=True)
                annotate(callee, binding="method")
            elif sym is not None and sym.kind in ("variable", "parameter"):
                self.error(f"'{name}' is a variable, not a function", n.line)
            elif name in self.funcs:
                sig = self.funcs[name]
                annotate(n, call_kind="function")
                annotate(callee, binding="function")
            else:
                self.error(f"Function '{name}' is not declared", n.line)
        elif callee.kind == "Member":
            obj = self.expr(callee.children[0])
            shown = callee.value
            if zt.is_class(obj):
                sig = self.find_method(obj.name, callee.value)
                if sig is None:
                    if self.find_field(obj.name, callee.value) is not None:
                        self.error(f"'{callee.value}' is a field of {obj.name}, not a method", n.line)
                    else:
                        self.error(f"Class '{obj.name}' has no method '{callee.value}'", n.line)
                else:
                    annotate(n, call_kind="method")
            elif obj.kind in ("array", "stack"):
                found = zt.builtin_method(obj, callee.value)
                if found is None:
                    self.error(f"Type {obj} has no method '{callee.value}'", n.line)
                else:
                    ptypes, ret = found
                    sig = FuncSig(callee.value, [(p, f"arg{i}") for i, p in enumerate(ptypes)], ret)
                    annotate(n, call_kind="builtin")
            elif obj != zt.ERROR:
                self.error(f"Type {obj} has no methods", n.line)
        else:
            self.expr(callee)
            self.error("This expression cannot be called", n.line)

        if sig is None:
            return zt.ERROR
        if len(arg_types) != len(sig.params):
            self.error(f"'{shown}' expects {len(sig.params)} argument(s) but {len(arg_types)} "
                       f"were given", n.line)
        else:
            for i, (at, (pt, pname)) in enumerate(zip(arg_types, sig.params), start=1):
                if not self.assignable(pt, at):
                    self.error(f"Argument {i} of '{shown}' ({pname}) expects {pt}, found {at}", n.line)
        annotate(n, sig=sig, param_types=sig.param_types())
        return sig.ret


# ---------------------------------------------------------------------------
# Convenience wrapper: source text -> (ast, errors, analyzer)
# ---------------------------------------------------------------------------
def analyze_source(source: str):
    """Lex + parse + analyze.

    Returns (ast, errors, analyzer).  `ast` is None only if there were lexical or
    syntax errors (then `errors` holds those messages and `analyzer` is None).
    Otherwise `errors` is the list of semantic error messages (possibly empty) and
    the AST carries the annotations described in this file's header.
    """
    ast, errors = parse_source(source)
    if ast is None:
        return None, errors, None
    analyzer = SemanticAnalyzer()
    sem_errors = analyzer.analyze(ast)
    return ast, [str(e) for e in sem_errors], analyzer
