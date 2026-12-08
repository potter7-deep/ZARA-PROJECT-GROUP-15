"""Week 1 - Symbol table for the Zara language.

Supports the Zara data types (int, float, string, array, stack), nested
scopes, and the four required operations:

    add       - declare a new symbol in the current scope
    update    - change the value of an existing variable/parameter
    search    - look a symbol up (returns the Symbol or None)
    retrieve  - look a symbol up (raises if it does not exist)

Each scope is a hash table (dict), and scopes are kept on a stack, so a
lookup walks from the innermost scope outwards (normal lexical scoping).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple

PRIMITIVE_TYPES = ("int", "float", "string", "array", "stack")
KINDS = ("variable", "parameter", "function", "method", "class")


class SymbolTableError(Exception):
    """Raised for redeclarations, undeclared names and type mismatches."""


class ZaraStack:
    """Runtime representation of Zara's `stack` type."""

    def __init__(self) -> None:
        self._items: list = []

    def push(self, item: Any) -> None:
        self._items.append(item)

    def pop(self) -> Any:
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self) -> Any:
        return self._items[-1]

    def is_empty(self) -> bool:
        return not self._items

    def __len__(self) -> int:
        return len(self._items)

    def __repr__(self) -> str:
        return f"Stack({self._items})"


@dataclass
class Symbol:
    name: str
    type: str                      # data type; return type for functions/methods
    kind: str = "variable"         # variable | parameter | function | method | class
    value: Any = None
    scope: str = "global"
    level: int = 0
    line: Optional[int] = None
    params: List[Tuple[str, str]] = field(default_factory=list)  # [(type, name)]
    parent: Optional[str] = None   # base class, for classes declared with `extends`

    def describe(self) -> str:
        if self.kind in ("function", "method"):
            sig = ", ".join(f"{t} {n}" for t, n in self.params)
            return f"({sig}) -> {self.type}"
        if self.kind == "class":
            return f"extends {self.parent}" if self.parent else "-"
        return "-" if self.value is None else repr(self.value)


class SymbolTable:
    def __init__(self) -> None:
        self._scopes: List[dict] = [{}]
        self._names: List[str] = ["global"]
        self._closed: List[Tuple[str, dict]] = []   # kept so dump() can show everything

    # ---- scope management -------------------------------------------------
    @property
    def level(self) -> int:
        return len(self._scopes) - 1

    @property
    def scope_name(self) -> str:
        return self._names[-1]

    def enter_scope(self, name: str = "block") -> None:
        self._scopes.append({})
        self._names.append(name)

    def exit_scope(self) -> None:
        if len(self._scopes) == 1:
            raise SymbolTableError("Cannot exit the global scope")
        self._closed.append((self._names.pop(), self._scopes.pop()))

    # ---- the four required operations ------------------------------------
    def add(self, name: str, type_: str, kind: str = "variable", value: Any = None,
            line: Optional[int] = None, params: Optional[list] = None,
            parent: Optional[str] = None) -> Symbol:
        if kind not in KINDS:
            raise SymbolTableError(f"Unknown symbol kind '{kind}'")
        if name in self._scopes[-1]:
            raise SymbolTableError(
                f"'{name}' is already declared in scope '{self.scope_name}'")
        self._check_type(type_, kind)
        if kind in ("variable", "parameter"):
            value = self._coerce(name, type_, value, initial=True)
        if kind == "class" and parent is not None:
            base = self.search(parent)
            if base is None or base.kind != "class":
                raise SymbolTableError(f"Base class '{parent}' is not declared")
        sym = Symbol(name, type_, kind, value, self.scope_name, self.level, line,
                     list(params or []), parent)
        self._scopes[-1][name] = sym
        return sym

    def update(self, name: str, value: Any) -> Symbol:
        sym = self.retrieve(name)
        if sym.kind not in ("variable", "parameter"):
            raise SymbolTableError(f"Cannot assign to {sym.kind} '{name}'")
        sym.value = self._coerce(name, sym.type, value)
        return sym

    def search(self, name: str, current_scope_only: bool = False) -> Optional[Symbol]:
        scopes = self._scopes[-1:] if current_scope_only else reversed(self._scopes)
        for scope in scopes:
            if name in scope:
                return scope[name]
        return None

    def retrieve(self, name: str) -> Symbol:
        sym = self.search(name)
        if sym is None:
            raise SymbolTableError(f"'{name}' is not declared")
        return sym

    # ---- helpers -----------------------------------------------------------
    def _is_class(self, name: str) -> bool:
        sym = self.search(name)
        return sym is not None and sym.kind == "class"

    def _check_type(self, type_: str, kind: str) -> None:
        if kind == "class" or type_ in PRIMITIVE_TYPES:
            return
        if kind in ("function", "method") and type_ == "void":
            return
        if self._is_class(type_):
            return
        raise SymbolTableError(f"Unknown type '{type_}'")

    def _coerce(self, name: str, type_: str, value: Any, initial: bool = False) -> Any:
        if value is None:
            if initial and type_ == "array":
                return []
            if initial and type_ == "stack":
                return ZaraStack()
            return None
        ok = {
            "int": isinstance(value, int) and not isinstance(value, bool),
            "float": isinstance(value, (int, float)) and not isinstance(value, bool),
            "string": isinstance(value, str),
            "array": isinstance(value, list),
            "stack": isinstance(value, ZaraStack),
        }.get(type_, True)          # class-typed values are not checked here
        if not ok:
            raise SymbolTableError(
                f"Type mismatch: cannot store {value.__class__.__name__} "
                f"{value!r} in '{name}' of type {type_}")
        return float(value) if type_ == "float" else value

    # ---- inspection --------------------------------------------------------
    def all_symbols(self) -> List[Symbol]:
        out: List[Symbol] = []
        for _, scope in self._closed:
            out.extend(scope.values())
        for scope in self._scopes:
            out.extend(scope.values())
        return out

    def dump(self) -> str:
        rows = [("NAME", "KIND", "TYPE", "SCOPE", "LINE", "VALUE / SIGNATURE")]
        for s in self.all_symbols():
            rows.append((s.name, s.kind, s.type, s.scope,
                         "" if s.line is None else str(s.line), s.describe()))
        widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
        lines = []
        for i, r in enumerate(rows):
            lines.append("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
            if i == 0:
                lines.append("  ".join("-" * w for w in widths))
        return "\n".join(lines)
