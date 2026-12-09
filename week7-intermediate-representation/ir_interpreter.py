"""A small interpreter for the Week 7 three-address code.

Zara has no print statement yet, so the easiest way to prove that the generated
IR is *correct* is to run it and look at the global variables afterwards.  The
tests do exactly that (e.g. factorial(5) must leave 120 in a global).

    globals_ = IRInterpreter(program).run()        # {"count": 0, "history": Stack([5]), ...}

Runtime errors (division by zero, index out of range, pop from an empty stack,
null dereference, use of an unassigned variable, or running past `max_steps`)
raise IRRuntimeError.
"""
from __future__ import annotations

import _paths  # noqa: F401

from typing import Any, Dict, List, Optional

from zara_ir import Const, IRFunction, IRProgram, Quad, compile_to_ir
from zara_symbols import ZaraStack


class IRRuntimeError(Exception):
    pass


class ZaraObject:
    """Runtime value of a class instance."""

    def __init__(self, cls: str) -> None:
        self.cls = cls
        self.fields: Dict[str, Any] = {}

    def __repr__(self) -> str:
        inner = ", ".join(f"{k}={v!r}" for k, v in self.fields.items())
        return f"{self.cls}({inner})"


def _int_div(a: int, b: int) -> int:
    if b == 0:
        raise IRRuntimeError("division by zero")
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _float_div(a: float, b: float) -> float:
    if b == 0:
        raise IRRuntimeError("division by zero")
    return a / b


def _dyn_div(a: Any, b: Any) -> Any:
    return _int_div(a, b) if isinstance(a, int) and isinstance(b, int) else _float_div(a, b)


def _equal(a: Any, b: Any) -> int:
    if isinstance(a, (ZaraObject, list, ZaraStack)) or isinstance(b, (ZaraObject, list, ZaraStack)):
        return int(a is b)
    return int(a == b)


BINARY = {
    "mul": lambda a, b: a * b,
    "sub": lambda a, b: a - b,
    "gt": lambda a, b: int(a > b),
    "eq": _equal,
}


class IRInterpreter:
    def __init__(self, program: IRProgram, max_steps: int = 1_000_000) -> None:
        self.prog = program
        self.globals: Dict[str, Any] = {}
        self.pending: List[Any] = []            # values pushed by `param`, consumed by the next call
        self.max_steps = max_steps
        self.steps = 0
        self._labels: Dict[str, Dict[str, int]] = {
            name: {q.arg1: i for i, q in enumerate(fn.code) if q.op == "label"}
            for name, fn in program.functions.items()
        }

    # ---- public --------------------------------------------------------------------------
    def run(self) -> Dict[str, Any]:
        self.call("__main__", [])
        return dict(self.globals)

    # ---- operand access ----------------------------------------------------------------------
    def read(self, frame: Dict[str, Any], x) -> Any:
        if isinstance(x, Const):
            return x.value
        table, key = (self.globals, x[1:]) if x.startswith("@") else (frame, x)
        if key not in table:
            raise IRRuntimeError(f"variable '{key}' used before it was assigned")
        return table[key]

    def write(self, frame: Dict[str, Any], x: str, value: Any) -> None:
        if x.startswith("@"):
            self.globals[x[1:]] = value
        else:
            frame[x] = value

    # ---- execution ------------------------------------------------------------------------------
    def call(self, name: str, args: List[Any]) -> Any:
        fn: IRFunction = self.prog.functions[name]
        frame: Dict[str, Any] = dict(zip(fn.params, args))
        labels = self._labels[name]
        code = fn.code
        pc = 0
        while pc < len(code):
            self.steps += 1
            if self.steps > self.max_steps:
                raise IRRuntimeError("step limit exceeded (infinite loop?)")
            q = code[pc]
            pc += 1
            op = q.op
            base = op.split(".")[0]
            if op == "label":
                continue
            if op == "copy":
                self.write(frame, q.result, self.read(frame, q.arg1))
            elif op == "jmp":
                pc = labels[q.arg1]
            elif op == "jz":
                if not self.read(frame, q.arg1):
                    pc = labels[q.arg2]
            elif op == "jnz":
                if self.read(frame, q.arg1):
                    pc = labels[q.arg2]
            elif base == "div":
                a, b = self.read(frame, q.arg1), self.read(frame, q.arg2)
                fnc = {"i": _int_div, "f": _float_div}.get(op.split(".")[1], _dyn_div)
                self.write(frame, q.result, fnc(a, b))
            elif base in BINARY:
                a, b = self.read(frame, q.arg1), self.read(frame, q.arg2)
                self.write(frame, q.result, BINARY[base](a, b))
            elif base == "neg":
                self.write(frame, q.result, -self.read(frame, q.arg1))
            elif op == "i2f":
                self.write(frame, q.result, float(self.read(frame, q.arg1)))
            elif op == "param":
                self.pending.append(self.read(frame, q.arg1))
            elif op == "call":
                args_ = self._take(q.n)
                value = self.call(q.arg1, args_)
                if q.result:
                    self.write(frame, q.result, value)
            elif op == "callm":
                obj = self.read(frame, q.arg1)
                args_ = self._take(q.n)
                value = self.call_method(obj, q.arg2, args_)
                if q.result:
                    self.write(frame, q.result, value)
            elif op == "ret":
                return None if q.arg1 is None else self.read(frame, q.arg1)
            elif op == "newarray":
                self.write(frame, q.result, [None] * self.read(frame, q.arg1))
            elif op == "newstack":
                self.write(frame, q.result, ZaraStack())
            elif op == "new":
                self.write(frame, q.result, ZaraObject(q.arg1))
            elif op == "aget":
                arr, i = self.read(frame, q.arg1), self.read(frame, q.arg2)
                self.write(frame, q.result, self._element(arr, i))
            elif op == "aset":
                arr = self.read(frame, q.result)
                i = self.read(frame, q.arg1)
                self._element(arr, i)                         # bounds / type check
                arr[i] = self.read(frame, q.arg2)
            elif op == "getfield":
                obj = self.read(frame, q.arg1)
                self._need_object(obj, q.arg2)
                self.write(frame, q.result, obj.fields[q.arg2])
            elif op == "setfield":
                obj = self.read(frame, q.result)
                self._need_object(obj, q.arg1)
                obj.fields[q.arg1] = self.read(frame, q.arg2)
            else:
                raise IRRuntimeError(f"unknown instruction {op!r}")
        return None

    # ---- helpers ----------------------------------------------------------------------------------
    def _take(self, n: int) -> List[Any]:
        if n == 0:
            return []
        args, self.pending = self.pending[-n:], self.pending[:-n]
        return args

    @staticmethod
    def _element(arr: Any, i: Any) -> Any:
        if not isinstance(arr, list):
            raise IRRuntimeError("indexing something that is not an array")
        if not 0 <= i < len(arr):
            raise IRRuntimeError(f"array index {i} out of range (length {len(arr)})")
        return arr[i]

    @staticmethod
    def _need_object(obj: Any, field_name: str) -> None:
        if not isinstance(obj, ZaraObject):
            raise IRRuntimeError(f"cannot access field '{field_name}' of null")

    def call_method(self, obj: Any, name: str, args: List[Any]) -> Any:
        if isinstance(obj, list):                              # array built-ins
            if name == "length":
                return len(obj)
            if name == "push":
                obj.append(args[0])
                return None
        elif isinstance(obj, ZaraStack):                       # stack built-ins
            try:
                if name == "push":
                    obj.push(args[0])
                    return None
                if name == "pop":
                    return obj.pop()
                if name == "peek":
                    return obj.peek()
            except IndexError:
                raise IRRuntimeError(f"{name} on an empty stack")
            if name == "is_empty":
                return int(obj.is_empty())
            if name == "size":
                return len(obj)
        elif isinstance(obj, ZaraObject):                      # user methods, dispatched on the real class
            cls: Optional[str] = obj.cls
            while cls is not None:
                if f"{cls}.{name}" in self.prog.functions:
                    return self.call(f"{cls}.{name}", [obj] + args)
                cls = self.prog.classes.get(cls)
        elif obj is None:
            raise IRRuntimeError(f"cannot call method '{name}' on null")
        raise IRRuntimeError(f"no method '{name}' on {type(obj).__name__}")


def run_source(source: str, max_steps: int = 1_000_000) -> Dict[str, Any]:
    """Compile and execute a Zara program; returns the final values of its global variables."""
    program, errors = compile_to_ir(source)
    if program is None:
        raise ValueError("; ".join(errors))
    return IRInterpreter(program, max_steps).run()
