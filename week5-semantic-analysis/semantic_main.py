"""Week 5 - semantic analysis demo.

    python semantic_main.py FILE [--symbols] [--types]   analyze one Zara file
    python semantic_main.py all                          run every file in samples/
    python semantic_main.py types                        demo of the ztypes helpers

    --symbols   print the symbol table (with full Zara types) after a successful check
    --types     print the AST with the type the analyzer found for every expression
"""
import sys
from pathlib import Path

import _paths  # noqa: F401
import ztypes as zt
from zara_semantic import analyze_source

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


def typed_tree(node, prefix: str = "", last: bool = True, root: bool = True, out=None) -> str:
    """Like Node.pretty() but shows `: type` for every node the analyzer typed."""
    out = [] if out is None else out
    label = node.kind if node.value is None else f"{node.kind}: {node.value}"
    t = getattr(node, "ztype", None)
    if t is not None:
        label += f"   : {t}"
    if root:
        out.append(label)
        child_prefix = ""
    else:
        out.append(prefix + ("└── " if last else "├── ") + label)
        child_prefix = prefix + ("    " if last else "│   ")
    for i, c in enumerate(node.children):
        typed_tree(c, child_prefix, i == len(node.children) - 1, False, out)
    return "\n".join(out)


def check_file(path: Path, symbols: bool = False, types: bool = False) -> bool:
    ast, errors, analyzer = analyze_source(path.read_text())
    if errors:
        label = "SYNTAX/LEXICAL ERROR" if ast is None else f"{len(errors)} SEMANTIC ERROR(S)"
        print(f"  REJECTED ({label})")
        for e in errors:
            print("   ", e)
        return False
    print("  ACCEPTED: program is semantically valid")
    if symbols:
        print(analyzer.symbol_report())
    if types:
        print(typed_tree(ast))
    return True


def demo_types() -> None:
    banner("ztypes.py helpers")
    cases = [
        ("is_assignable(float, int)", zt.is_assignable(zt.FLOAT, zt.INT)),
        ("is_assignable(int, float)", zt.is_assignable(zt.INT, zt.FLOAT)),
        ("is_assignable(array<float>, array<int>)",
         zt.is_assignable(zt.array_of(zt.FLOAT), zt.array_of(zt.INT))),
        ("is_assignable(array<any>, array<int>)",
         zt.is_assignable(zt.array_of(zt.ANY), zt.array_of(zt.INT))),
        ("unify([int, float])", zt.unify([zt.INT, zt.FLOAT])),
        ("unify([string, int])", zt.unify([zt.STRING, zt.INT])),
        ("builtin_method(stack<int>, 'pop')", zt.builtin_method(zt.stack_of(zt.INT), "pop")),
    ]
    for label, result in cases:
        print(f"  {label:<42} -> {result if not isinstance(result, tuple) else (list(map(str, result[0])), str(result[1]))}")


def run_all() -> None:
    demo_types()
    for f in sorted(SAMPLES.glob("*.zara")):
        banner(f"samples/{f.name}")
        check_file(f, symbols=(f.name == "valid.zara"))


def main(argv) -> None:
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if args == ["all"]:
        run_all()
    elif args == ["types"]:
        demo_types()
    elif len(args) == 1:
        sys.exit(0 if check_file(Path(args[0]), "--symbols" in flags, "--types" in flags) else 1)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
