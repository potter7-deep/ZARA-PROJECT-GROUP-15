"""Zara compiler front-end demo.

    python main.py symtable            Week 1 - symbol table demo
    python main.py lex FILE            Week 2 - print tokens / lexical errors
    python main.py parse FILE [--ast]  Week 3 - parse a file (optionally print the AST)
    python main.py all                 run every demo on the files in samples/
"""
import sys
from collections import Counter
from pathlib import Path

from zara_lexer import Lexer
from zara_parser import parse_source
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
def demo_lex(path: Path, show_tokens: bool = True) -> None:
    tokens, errors = Lexer(path.read_text()).tokenize()
    if show_tokens:
        for t in tokens:
            print(t)
    else:
        counts = Counter(t.kind for t in tokens)
        print("  token counts:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print(f"  -> {len(tokens) - 1} tokens, {len(errors)} lexical error(s)")
    for e in errors:
        print("  ", e)


def demo_parse(path: Path, show_ast: bool = False) -> None:
    ast, errors = parse_source(path.read_text())
    if errors:
        print(f"  REJECTED: {errors[0]}")
    else:
        print("  ACCEPTED: program is syntactically valid")
        if show_ast:
            print(ast.pretty())


def run_all() -> None:
    demo_symtable()
    banner("WEEK 2 - Lexer on samples/valid.zara (first 25 tokens)")
    tokens, _ = Lexer((SAMPLES / "valid.zara").read_text()).tokenize()
    for t in tokens[:25]:
        print(t)
    demo_lex(SAMPLES / "valid.zara", show_tokens=False)
    banner("WEEK 2 - Lexical error detection on samples/lex_errors.zara")
    demo_lex(SAMPLES / "lex_errors.zara", show_tokens=False)
    banner("WEEK 3 - Parser: valid program")
    demo_parse(SAMPLES / "valid.zara")
    banner("WEEK 3 - Parser: invalid programs")
    for f in sorted(SAMPLES.glob("invalid*.zara")):
        print(f"{f.name}:")
        demo_parse(f)


def main(argv) -> None:
    if len(argv) >= 2 and argv[1] == "symtable":
        demo_symtable()
    elif len(argv) >= 3 and argv[1] == "lex":
        demo_lex(Path(argv[2]))
    elif len(argv) >= 3 and argv[1] == "parse":
        demo_parse(Path(argv[2]), "--ast" in argv)
    elif len(argv) >= 2 and argv[1] == "all":
        run_all()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
