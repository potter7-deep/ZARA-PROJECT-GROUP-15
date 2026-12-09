# Week 7 - Intermediate representation (three-address code)

| File | Purpose |
|------|---------|
| `zara_ir.py` | `Quad`, `IRProgram`, `IRGenerator`, `compile_to_ir()` (instruction set described in the header) |
| `ir_interpreter.py` | Runs the IR so tests can check that the generated code really computes the right answer |
| `ir_main.py` | Command-line demo (`--table` prints quadruples, `--run` executes) |
| `test_ir.py` | Unit tests (code shape + execution + runtime errors) |
| `samples/` | `arithmetic`, `factorial`, `loops`, `objects`, `valid` |

Operand naming: `@x` global, `x` local, `t1` temp. Opcodes are typed (`mul.i`, `mul.f`, `eq.s`, ...).
The code is intentionally unoptimized - that is the input for Week 8.

    python ir_main.py all
    python ir_main.py samples/factorial.zara --table --run
    python -m unittest test_ir -v
