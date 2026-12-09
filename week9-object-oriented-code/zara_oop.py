"""Week 9 - class layout and inherited-method views over Zara's IR program."""
from __future__ import annotations

import _paths  # noqa: F401

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from zara_ir import IRProgram, compile_to_ir


@dataclass(frozen=True)
class ClassLayout:
    name: str
    parent: Optional[str]
    fields: Tuple[str, ...]
    methods: Tuple[str, ...]


def compile_oop(source: str) -> Tuple[Optional[IRProgram], List[str]]:
    """Compile source containing Zara class features through the Week 7 pipeline."""
    return compile_to_ir(source)


def class_layouts(program: IRProgram) -> Dict[str, ClassLayout]:
    """Report each class's own fields and methods from its generated IR."""
    layouts = {}
    for name, parent in program.classes.items():
        initializer = program.functions.get(f"{name}.__init__")
        fields = []
        if initializer is not None:
            for instruction in initializer.code:
                if (instruction.op == "setfield" and instruction.result == "this"
                        and isinstance(instruction.arg1, str)
                        and instruction.arg1 not in fields):
                    fields.append(instruction.arg1)
        prefix = name + "."
        methods = tuple(
            function_name[len(prefix):]
            for function_name in program.functions
            if function_name.startswith(prefix) and function_name != f"{name}.__init__"
        )
        layouts[name] = ClassLayout(name, parent, tuple(fields), methods)
    return layouts


def resolve_methods(program: IRProgram, class_name: str) -> Dict[str, str]:
    """Return each visible method and the class that supplies its implementation."""
    if class_name not in program.classes:
        raise ValueError(f"Unknown Zara class '{class_name}'")
    methods: Dict[str, str] = {}
    current: Optional[str] = class_name
    visited = set()
    while current is not None:
        if current in visited:
            raise ValueError(f"Inheritance cycle involving Zara class '{current}'")
        visited.add(current)
        prefix = current + "."
        for function_name in program.functions:
            if function_name.startswith(prefix) and function_name != f"{current}.__init__":
                method = function_name[len(prefix):]
                methods.setdefault(method, current)
        current = program.classes.get(current)
    return methods


def format_class_report(program: IRProgram) -> str:
    layouts = class_layouts(program)
    lines = ["Zara class hierarchy"]
    for name, layout in layouts.items():
        parent = f" extends {layout.parent}" if layout.parent else ""
        fields = ", ".join(layout.fields) if layout.fields else "(none)"
        lines.append(f"{name}{parent}")
        lines.append(f"  own fields: {fields}")
        methods = resolve_methods(program, name)
        if methods:
            rendered = ", ".join(f"{method} [{owner}]" for method, owner in methods.items())
        else:
            rendered = "(none)"
        lines.append(f"  visible methods: {rendered}")
    return "\n".join(lines)
