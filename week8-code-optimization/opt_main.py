"""Week 8 - show and run the Zara IR before and after optimization."""
import sys
from pathlib import Path

import _paths  # noqa: F401
from ir_interpreter import IRInterpreter, IRRuntimeError
from zara_ir import compile_to_ir
from zara_optimizer import optimize_program

SAMPLES = Path(__file__).parent / "samples"


def show(path: Path, run: bool = False) -> bool:
    program, errors = compile_to_ir(path.read_text())
    if program is None:
        print("REJECTED")
        for error in errors:
            print(" ", error)
        return False

    optimized, stats = optimize_program(program)
    print("BEFORE OPTIMIZATION")
    print(program.pretty())
    print("\nAFTER OPTIMIZATION")
    print(optimized.pretty())
    print(
        "\nOptimization summary: "
        f"{stats.constants_folded} constant operation(s) folded, "
        f"{stats.dead_instructions_removed} dead instruction(s) removed, "
        f"{stats.loop_invariants_hoisted} loop-invariant instruction(s) hoisted, "
        f"{stats.unreachable_instructions_removed} unreachable instruction(s) removed."
    )
    print(f"Instruction count: {program.instruction_count()} -> {optimized.instruction_count()}")
    if run:
        try:
            result = IRInterpreter(optimized).run()
        except IRRuntimeError as error:
            print(f"runtime error: {error}")
            return False
        print("\nFinal global values from optimized IR:")
        for name, value in result.items():
            print(f"  {name} = {value!r}")
    return True


def main(argv) -> None:
    args = [arg for arg in argv[1:] if not arg.startswith("--")]
    flags = {arg for arg in argv[1:] if arg.startswith("--")}
    if args == ["all"]:
        status = 0
        for path in sorted(SAMPLES.glob("*.zara")):
            print(f"\n===== {path.name} =====")
            status |= not show(path, run=True)
        sys.exit(int(bool(status)))
    if len(args) == 1:
        sys.exit(0 if show(Path(args[0]), "--run" in flags) else 1)
    print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
