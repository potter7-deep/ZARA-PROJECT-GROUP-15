"""Type representation for the Zara language.

The ``Type`` class, the constants and the constructors at the top of this file
are the original definitions.  The section "Week 5 additions" was added for the
semantic analyzer (zara_semantic.py): assignment compatibility, numeric
promotion, element-type unification and the built-in array / stack methods.
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Type:
    kind: str  # int, float, string, void, array, stack, class, error, any
    elem: Optional["Type"] = None  # element type for array / stack
    name: Optional[str] = None  # class name for class types

    def __str__(self):
        if self.kind in ("array", "stack"):
            return f"{self.kind}<{self.elem}>"
        if self.kind == "class":
            return self.name
        return self.kind


INT = Type("int")
FLOAT = Type("float")
STRING = Type("string")
VOID = Type("void")
ERROR = Type("error")  # produced after an error, suppresses cascading errors


def array_of(t: Type) -> Type:
    return Type("array", elem=t)


def stack_of(t: Type) -> Type:
    return Type("stack", elem=t)


def class_type(name: str) -> Type:
    return Type("class", name=name)


def is_numeric(t: Type) -> bool:
    return t in (INT, FLOAT)


# ---------------------------------------------------------------------------
# Week 5 additions
# ---------------------------------------------------------------------------

# "Unknown" type.  Zara declares collections without an element type
# (`array nums;`, `stack history;`), so their element type is ANY until an
# initializer says otherwise.  ANY is compatible with every other type.
ANY = Type("any")

# Zara's data-type keywords -> Type.  The collection types start with ANY elements.
PRIMITIVES: Dict[str, Type] = {
    "int": INT,
    "float": FLOAT,
    "string": STRING,
    "array": array_of(ANY),
    "stack": stack_of(ANY),
}


def is_array(t: Type) -> bool:
    return t.kind == "array"


def is_stack(t: Type) -> bool:
    return t.kind == "stack"


def is_class(t: Type) -> bool:
    return t.kind == "class"


def is_numeric_or_any(t: Type) -> bool:
    """Numeric operand test that lets unknown (ANY) and already-erroneous types through."""
    return t in (INT, FLOAT, ANY, ERROR)


def common_numeric(a: Type, b: Type) -> Type:
    """Result type of an arithmetic operator: float if either side is float."""
    if ANY in (a, b):
        return ANY
    return FLOAT if FLOAT in (a, b) else INT


def _elem_ok(a: Optional[Type], b: Optional[Type]) -> bool:
    return a == b or a is None or b is None or any(t in (ANY, ERROR) for t in (a, b))


def is_assignable(target: Type, value: Type,
                  is_subclass: Optional[Callable[[str, str], bool]] = None) -> bool:
    """Can a value of type `value` be stored in something of type `target`?

    * identical types, and anything involving ANY / ERROR, are fine
    * int widens to float (but float does NOT narrow to int)
    * array<T> / stack<T> need matching element types (ANY matches anything)
    * a class value may be stored in a variable of one of its base classes
      (`is_subclass(sub, base)` is supplied by the analyzer, which knows the classes)
    * void is never a value
    """
    if ERROR in (target, value):
        return True
    if VOID in (target, value):
        return False
    if target == value or ANY in (target, value):
        return True
    if target == FLOAT and value == INT:
        return True
    if target.kind == value.kind and target.kind in ("array", "stack"):
        return _elem_ok(target.elem, value.elem)
    if is_class(target) and is_class(value) and is_subclass is not None:
        return is_subclass(value.name, target.name)
    return False


def unify(types: Sequence[Type],
          is_subclass: Optional[Callable[[str, str], bool]] = None) -> Optional[Type]:
    """Smallest single type that every type in `types` can be stored in (None if there is none).

    [int, int] -> int,  [int, float] -> float,  [string, int] -> None
    """
    if not types:
        return ANY
    result = types[0]
    for t in types[1:]:
        if is_assignable(result, t, is_subclass):
            continue
        if is_assignable(t, result, is_subclass):
            result = t
        else:
            return None
    return result


# Built-in methods of the two collection types: name -> (parameter types, return type)
def builtin_method(t: Type, name: str) -> Optional[Tuple[List[Type], Type]]:
    """Signature of a built-in method of `array<T>` / `stack<T>`, or None if there is no such method."""
    e = t.elem if t.elem is not None else ANY
    if t.kind == "stack":
        table = {
            "push": ([e], VOID),
            "pop": ([], e),
            "peek": ([], e),
            "is_empty": ([], INT),
            "size": ([], INT),
        }
    elif t.kind == "array":
        table = {
            "length": ([], INT),
            "push": ([e], VOID),
        }
    else:
        return None
    return table.get(name)
