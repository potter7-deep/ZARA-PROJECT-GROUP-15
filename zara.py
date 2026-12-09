#!/usr/bin/env python3
"""Zara - single entry point for every compiler stage.

    python zara.py run    FILE            compile to three-address code and execute it
    python zara.py check  FILE            lex + parse + semantic analysis (no execution)
    python zara.py tokens FILE            lexer output
    python zara.py parse  FILE [--lr] [--tree]   syntax check (recursive descent, or --lr bottom-up)
    python zara.py ir     FILE            print the three-address code (add --table for quadruples)
    python zara.py optimize FILE [--run]  Week 8: optimize IR and optionally execute it
    python zara.py oop FILE               Week 9: show class layout and execute OOP features
    python zara.py test                   run the unit tests of every week
    python zara.py demo                   run every week's demo

Exit status is 0 on success, 1 if the program is rejected or fails at run time.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for week in sorted(ROOT.glob("week*-*")):
    sys.path.append(str(week))

TESTS = [("week1-symbol-table", "test_symbols"), ("week2-lexical-analysis", "test_lexer"),
         ("week3-recursive-descent-parser", "test_parser"), ("week4-bottom-up-parser", "test_lr_parser"),
         ("week5-semantic-analysis", "test_semantic"),
         ("week6-syntax-directed-translation", "test_sdt"), ("week7-intermediate-representation", "test_ir"),
         ("week8-code-optimization", "test_optimizer"), ("week9-object-oriented-code", "test_oop")]
DEMOS = [("week1-symbol-table", "symtable_main.py"), ("week2-lexical-analysis", "lex_main.py"),
         ("week3-recursive-descent-parser", "parse_main.py"), ("week4-bottom-up-parser", "lr_main.py"),
         ("week5-semantic-analysis", "semantic_main.py"),
         ("week6-syntax-directed-translation", "sdt_main.py"), ("week7-intermediate-representation", "ir_main.py"),
         ("week8-code-optimization", "opt_main.py"), ("week9-object-oriented-code", "oop_main.py")]


def read(path: str) -> str:
    try:
        return Path(path).read_text()
    except OSError as exc:
        sys.exit(f"zara: cannot read {path}: {exc.strerror}")


def fail(errors) -> int:
    print("REJECTED")
    for e in errors:
        print("  ", e)
    return 1


def cmd_tokens(path, flags) -> int:
    from zara_lexer import Lexer
    tokens, errors = Lexer(read(path)).tokenize()
    for t in tokens:
        print(t)
    for e in errors:
        print(e)
    return 1 if errors else 0


def cmd_parse(path, flags) -> int:
    if "--lr" in flags:
        from zara_lr_parser import parse_source_lr as parse
    else:
        from zara_parser import parse_source as parse
    tree, errors = parse(read(path))
    if errors:
        return fail(errors)
    print("OK: syntactically valid")
    if "--tree" in flags:
        print(tree.pretty())
    return 0


def cmd_check(path, flags) -> int:
    from zara_semantic import analyze_source
    ast, errors, analyzer = analyze_source(read(path))
    if errors:
        return fail(errors)
    print("OK: program is valid")
    if "--symbols" in flags:
        print(analyzer.symbol_report())
    return 0


def cmd_ir(path, flags) -> int:
    from zara_ir import compile_to_ir
    program, errors = compile_to_ir(read(path))
    if program is None:
        return fail(errors)
    print(program.quad_table() if "--table" in flags else program.pretty())
    return 0


def cmd_optimize(path, flags) -> int:
    from ir_interpreter import IRInterpreter, IRRuntimeError
    from zara_ir import compile_to_ir
    from zara_optimizer import optimize_program
    program, errors = compile_to_ir(read(path))
    if program is None:
        return fail(errors)
    optimized, stats = optimize_program(program)
    print("== Before optimization")
    print(program.pretty())
    print("\n== After optimization")
    print(optimized.pretty())
    print(
        "\nOptimization summary: "
        f"{stats.constants_folded} folded, "
        f"{stats.dead_instructions_removed} dead instruction(s) removed, "
        f"{stats.loop_invariants_hoisted} loop invariant(s) hoisted, "
        f"{stats.unreachable_instructions_removed} unreachable instruction(s) removed."
    )
    print(f"Instruction count: {program.instruction_count()} -> {optimized.instruction_count()}")
    if "--run" in flags:
        try:
            result = IRInterpreter(optimized).run()
        except IRRuntimeError as exc:
            print(f"runtime error: {exc}")
            return 1
        print("\nFinal values of global variables:")
        for name, value in result.items():
            print(f"  {name} = {value!r}")
    return 0


def cmd_oop(path, flags) -> int:
    from ir_interpreter import IRInterpreter, IRRuntimeError
    from zara_oop import compile_oop, format_class_report
    program, errors = compile_oop(read(path))
    if program is None:
        return fail(errors)
    print(format_class_report(program))
    try:
        result = IRInterpreter(program).run()
    except IRRuntimeError as exc:
        print(f"runtime error: {exc}")
        return 1
    print("\nFinal values of global variables:")
    for name, value in result.items():
        print(f"  {name} = {value!r}")
    return 0


def cmd_run(path, flags) -> int:
    from ir_interpreter import IRInterpreter, IRRuntimeError
    from zara_ir import compile_to_ir
    program, errors = compile_to_ir(read(path))
    if program is None:
        return fail(errors)
    try:
        result = IRInterpreter(program).run()
    except IRRuntimeError as exc:
        print(f"runtime error: {exc}")
        return 1
    print("final values of global variables:")
    for name, value in result.items():
        print(f"  {name} = {value!r}")
    return 0


def cmd_test(*_) -> int:
    print("== repository")
    status = subprocess.run([sys.executable, "-m", "unittest", "test_repo"], cwd=ROOT).returncode
    for folder, module in TESTS:
        print(f"== {folder}")
        status |= subprocess.run([sys.executable, "-m", "unittest", module], cwd=ROOT / folder).returncode
    return 1 if status else 0


def cmd_demo(*_) -> int:
    status = 0
    for folder, script in DEMOS:
        print(f"\n##### {folder}")
        status |= subprocess.run([sys.executable, script, "all"], cwd=ROOT / folder).returncode
    return 1 if status else 0


FILE_COMMANDS = {
    "run": cmd_run,
    "check": cmd_check,
    "tokens": cmd_tokens,
    "parse": cmd_parse,
    "ir": cmd_ir,
    "optimize": cmd_optimize,
    "oop": cmd_oop,
}


def main(argv) -> int:
    if len(argv) >= 2 and argv[1] in ("test", "demo"):
        return {"test": cmd_test, "demo": cmd_demo}[argv[1]]()
    files = [a for a in argv[2:] if not a.startswith("--")]
    if len(argv) < 3 or argv[1] not in FILE_COMMANDS or len(files) != 1:
        print(__doc__)
        return 2
    return FILE_COMMANDS[argv[1]](files[0], {a for a in argv[2:] if a.startswith("--")})


if __name__ == "__main__":
    sys.exit(main(sys.argv))
