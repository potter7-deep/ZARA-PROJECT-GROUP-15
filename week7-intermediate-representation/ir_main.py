"""Week 7 - intermediate code (three-address code) demo.

    python ir_main.py FILE [--table] [--run]    print the IR of FILE
                                                (--table: as quadruples, --run: execute it)
    python ir_main.py all                       run every file in samples/
"""
import sys
from pathlib import Path

import _paths  # noqa: F401
from ir_interpreter import IRInterpreter, IRRuntimeError
from zara_ir import compile_to_ir

SAMPLES = Path(__file__).parent / "samples"


def banner(title: str) -> None:
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


def run_file(path: Path, table: bool = False, run: bool = False) -> bool:
    program, errors = compile_to_ir(path.read_text())
    if program is None:
        print("  REJECTED")
        for e in errors:
            print("   ", e)
        return False
    print(program.quad_table() if table else program.pretty())
    print(f"\n  -> {len(program.functions)} function(s), {program.instruction_count()} instructions")
    if run:
        try:
            result = IRInterpreter(program).run()
        except IRRuntimeError as exc:
            print(f"  runtime error: {exc}")
            return False
        print("  final globals:")
        for name, value in result.items():
            print(f"    {name} = {value!r}")
    return True


def main(argv) -> None:
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if args == ["all"]:
        for f in sorted(SAMPLES.glob("*.zara")):
            banner(f"samples/{f.name}")
            run_file(f, run=True)
    elif len(args) == 1:
        sys.exit(0 if run_file(Path(args[0]), "--table" in flags, "--run" in flags) else 1)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
