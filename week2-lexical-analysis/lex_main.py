"""Week 2 - lexical analyzer demo.

    python lex_main.py FILE    print tokens and lexical errors of FILE
    python lex_main.py all     summarise every file in samples/
"""
import sys
from collections import Counter
from pathlib import Path

import _paths  # noqa: F401
from zara_lexer import Lexer

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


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


def main(argv) -> None:
    if len(argv) >= 3 and argv[1] == "lex":
        argv = argv[:1] + argv[2:]
    if len(argv) >= 2 and argv[1] == "all":
        for f in sorted(SAMPLES.glob("*.zara")):
            banner(f"samples/{f.name}")
            demo_lex(f, show_tokens=False)
    elif len(argv) >= 2:
        demo_lex(Path(argv[1]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
