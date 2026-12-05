"""Type representation for the Zara language."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Type:
    kind: str                      # int, float, string, void, array, stack, class, error
    elem: Optional["Type"] = None  # element type for array / stack
    name: Optional[str] = None     # class name for class types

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
