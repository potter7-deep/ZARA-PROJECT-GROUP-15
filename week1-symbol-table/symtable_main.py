"""Week 1 - symbol table demo.

    python symtable_main.py        run the demo (mirrors samples/valid.zara)
"""
import sys
from collections import Counter
from pathlib import Path

import _paths  # noqa: F401
from zara_symbols import SymbolTable, SymbolTableError, ZaraStack

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


# --------------------------------------------------------------------------


def demo_symtable() -> None:
    banner("WEEK 1 - Symbol table (mirrors samples/valid.zara)")
    st = SymbolTable()

    # global variable declarations: one of every Zara data type
    st.add("count", "int", value=10, line=2)
    st.add("ratio", "float", value=2.5, line=3)
    st.add("name", "string", value="Zara", line=4)
    st.add("nums", "array", value=[1, 2, 3, 4], line=5)
    st.add("history", "stack", line=6)             # auto-initialised to an empty stack

    # subprograms: parameters live in the function's own scope
    st.add("square", "int", kind="function", params=[("int", "n")], line=8)
    st.enter_scope("square")
    st.add("n", "int", kind="parameter", line=8)
    assert st.search("count").scope == "global"    # outer scope still visible
    st.exit_scope()

    st.add("report", "void", kind="function", params=[("string", "label"), ("int", "value")], line=16)

    # classes, inheritance, methods
    st.add("Animal", "Animal", kind="class", line=21)
    st.enter_scope("Animal")
    st.add("sound", "string", value="...", line=22)
    st.add("legs", "int", value=4, line=23)
    st.add("speak", "string", kind="method", line=24)
    st.exit_scope()
    st.add("Dog", "Dog", kind="class", parent="Animal", line=27)
    st.enter_scope("Dog")
    st.add("breed", "string", line=28)
    st.add("setBreed", "void", kind="method", params=[("string", "b")], line=29)
    st.exit_scope()
    st.add("rex", "Dog", line=33)                  # class-typed variable

    print(st.dump())

    banner("Checking the table")
    def check(label, cond):
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}")
        assert cond, label

    # search / retrieve
    check("search finds 'count'", st.search("count") is not None)
    check("search('missing') is None", st.search("missing") is None)
    check("retrieve('ratio').type == float", st.retrieve("ratio").type == "float")
    check("retrieve('square').params == [(int, n)]", st.retrieve("square").params == [("int", "n")])
    check("Dog extends Animal", st.retrieve("Dog").parent == "Animal")
    check("stack declared without value is empty ZaraStack",
          isinstance(st.retrieve("history").value, ZaraStack) and st.retrieve("history").value.is_empty())
    check("'n' not visible after leaving square()", st.search("n") is None)

    # update
    st.update("count", 99)
    check("update count -> 99", st.retrieve("count").value == 99)
    st.update("ratio", 3)
    check("int widened to float on update (3 -> 3.0)", st.retrieve("ratio").value == 3.0
          and isinstance(st.retrieve("ratio").value, float))

    # error handling
    def raises(label, fn):
        try:
            fn()
        except SymbolTableError as e:
            print(f"  [PASS] {label}: {e}")
        else:
            raise AssertionError(f"{label}: expected SymbolTableError")

    raises("redeclaration rejected", lambda: st.add("count", "int"))
    raises("type mismatch on update", lambda: st.update("count", "hello"))
    raises("float into int rejected", lambda: st.update("count", 1.5))
    raises("undeclared retrieve", lambda: st.retrieve("ghost"))
    raises("unknown type", lambda: st.add("w", "banana"))
    raises("assigning to a function", lambda: st.update("square", 3))

    # shadowing
    st.enter_scope("block")
    st.add("count", "string", value="shadow")       # legal: different scope
    check("inner 'count' shadows outer", st.retrieve("count").type == "string")
    st.exit_scope()
    check("outer 'count' restored after scope exit", st.retrieve("count").type == "int")
    print("\nAll symbol-table checks passed.")


# --------------------------------------------------------------------------


def main(argv) -> None:
    demo_symtable()


if __name__ == "__main__":
    main(sys.argv)
