"""Week 9 - compile and demonstrate Zara classes, inheritance, and methods."""
import sys
from pathlib import Path

import _paths  # noqa: F401
from ir_interpreter import IRInterpreter, IRRuntimeError
from zara_oop import compile_oop, format_class_report

SAMPLES = Path(__file__).parent / "samples"


def demonstrate(path: Path) -> bool:
    source = path.read_text()
    program, errors = compile_oop(source)
    if program is None:
        print("REJECTED")
        for error in errors:
            print(" ", error)
        return False
    print(format_class_report(program))
    try:
        values = IRInterpreter(program).run()
    except IRRuntimeError as error:
        print(f"runtime error: {error}")
        return False
    print("\nFinal global values:")
    for name, value in values.items():
        print(f"  {name} = {value!r}")
    return True


def main(argv) -> None:
    args = [arg for arg in argv[1:] if not arg.startswith("--")]
    if args == ["all"]:
        status = 0
        for path in sorted(SAMPLES.glob("*.zara")):
            print(f"\n===== {path.name} =====")
            status |= not demonstrate(path)
        sys.exit(int(bool(status)))
    if len(args) == 1:
        sys.exit(0 if demonstrate(Path(args[0])) else 1)
    print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
