"""Week 3 - recursive descent parser demo.

    python parse_main.py FILE [--ast]   parse FILE (optionally print the AST)
    python parse_main.py all            run every file in samples/
"""
import sys
from collections import Counter
from pathlib import Path

import _paths  # noqa: F401
from zara_parser import parse_source

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


# --------------------------------------------------------------------------


def demo_parse(path: Path, show_ast: bool = False) -> None:
    ast, errors = parse_source(path.read_text())
    if errors:
        print(f"  REJECTED: {errors[0]}")
    else:
        print("  ACCEPTED: program is syntactically valid")
        if show_ast:
            print(ast.pretty())


def main(argv) -> None:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if args == ["all"]:
        for f in sorted(SAMPLES.glob("*.zara")):
            print(f"{f.name}:")
            demo_parse(f)
    elif len(args) == 1:
        demo_parse(Path(args[0]), "--ast" in argv)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
