"""Week 6 - syntax-directed translation demo.

    python sdt_main.py FILE [--tree]     postfix translation of FILE (--tree: annotated parse tree)
    python sdt_main.py --sdd             print the syntax-directed definition (attributes + rules)
    python sdt_main.py all               run every file in samples/
"""
import sys
from pathlib import Path

import _paths  # noqa: F401
from zara_sdt import annotated_tree, sdd_table, translate_source

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


def run_file(path: Path, tree: bool = False) -> bool:
    ast, translator, errors = translate_source(path.read_text())
    if errors:
        print("  REJECTED")
        for e in errors:
            print("   ", e)
        return False
    print("\n".join(translator.lines))
    if tree:
        print("\n--- annotated parse tree ---")
        print(annotated_tree(ast))
    return True


def main(argv) -> None:
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if "--sdd" in flags:
        print(sdd_table())
    elif args == ["all"]:
        banner("Syntax-directed definition")
        print(sdd_table())
        for f in sorted(SAMPLES.glob("*.zara")):
            banner(f"samples/{f.name}  (postfix translation)")
            run_file(f)
    elif len(args) == 1:
        sys.exit(0 if run_file(Path(args[0]), "--tree" in flags) else 1)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
