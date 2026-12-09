"""Week 4 - bottom-up (shift-reduce) parser demo.

    python lr_main.py FILE [--tree]   parse FILE with the LR parser
    python lr_main.py lrdemo          trace, conflicts and how they are resolved
    python lr_main.py all             run every file in samples/
"""
import sys
from collections import Counter
from pathlib import Path

import _paths  # noqa: F401
from zara_lr_parser import PRODUCTIONS, build_tables, parse_source_lr

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


# --------------------------------------------------------------------------


def demo_lr(path: Path, show_tree: bool = False) -> None:
    tree, errors = parse_source_lr(path.read_text())
    if errors:
        print(f"  REJECTED: {errors[0]}")
    else:
        print("  ACCEPTED: program is syntactically valid")
        if show_tree:
            print(tree.pretty())


def demo_lr_internals() -> None:
    banner("WEEK 4 - Shift-reduce trace for:  int x = 1 - 2 * 3;")
    trace: list = []
    parse_source_lr("int x = 1 - 2 * 3;", trace)
    print(f"{'stack (top 8 symbols)':<40} | {'next':<6} | action")
    print("-" * 78)
    print("\n".join(trace))
    print("\nNote: after 'expr - expr' the lookahead '*' is SHIFTed (not reduced), so 2 * 3 groups first.")

    t = build_tables()
    banner("WEEK 4 - LR automaton and conflicts")
    print(f"  {len(PRODUCTIONS) - 1} productions, {t.n_states} states, {len(t.conflicts)} conflicts "
          f"(all resolved; none left unresolved, 0 reduce/reduce)")
    by_kind = Counter("dangling else (default shift)" if "else" in c else
                      "precedence / associativity" for c in t.conflicts)
    for k, n in by_kind.items():
        print(f"    {n:>3} x {k}")
    print("\n  Dangling else, the one conflict precedence cannot decide:")
    print("   ", next(c for c in t.conflicts if "else" in c))
    print("  Sample precedence resolutions:")
    for c in [c for c in t.conflicts if "expr -> expr - expr" in c and "'*'" in c or
              "expr -> expr - expr" in c and "'-'" in c or "expr -> expr = expr" in c and "'='" in c]:
        print("   ", c)

    banner("WEEK 4 - Dangling else: 'if (a) if (b) x = 1; else x = 2;'")
    tree, _ = parse_source_lr("if (a) if (b) x = 1; else x = 2;")
    print("  else attaches to the NEAREST if (the inner ifStmt has 7 children, the outer 5):")
    print(tree.pretty())


def main(argv) -> None:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if args == ["lrdemo"]:
        demo_lr_internals()
    elif args == ["all"]:
        for f in sorted(SAMPLES.glob("*.zara")):
            print(f"{f.name}:")
            demo_lr(f)
        demo_lr_internals()
    elif len(args) == 1:
        demo_lr(Path(args[0]), "--tree" in argv)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
