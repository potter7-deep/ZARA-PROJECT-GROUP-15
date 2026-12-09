# ZARA-PROJECT-GROUP-15

Zara is a small programming language (Integer, Float, String, Array, Stack;
operators `= * / - > ==`; if-else, do-while and for; functions and methods;
classes with inheritance). This repository builds its compiler one stage per
week, in Python 3.8+ with no dependencies. Each folder has its own README with
the commands to run it, and each later week reuses the earlier modules.

**To run a program, see [RUNNING.md](RUNNING.md):** `python zara.py run FILE`.

## Project folders

| Folder | Stage | Contents |
|--------|-------|----------|
| `week1-4/` | Front-end | Symbol table, regex lexer, recursive-descent parser (builds the AST used by later weeks), and a table-driven SLR(1) shift-reduce parser that reports and resolves grammar conflicts |
| `week5-semantic-analysis/` | Semantic analysis | Type checking, name resolution, call/return/class checks (`ztypes.py`, `zara_semantic.py`) |
| `week6-syntax-directed-translation/` | Syntax-directed translation | Attribute-based translation of the AST (`zara_sdt.py`) |
| `week7-intermediate-representation/` | Intermediate code | Three-address code generator plus an interpreter to run it (`zara_ir.py`, `ir_interpreter.py`) |

## Running the tests

    python zara.py test        # everything

Or one folder at a time:

    cd week1-4 && python -m unittest test_zara
    cd week5-semantic-analysis && python -m unittest test_semantic
    cd week6-syntax-directed-translation && python -m unittest test_sdt
    cd week7-intermediate-representation && python -m unittest test_ir

## Planned folders

Each later weekly assignment goes in its own folder:

- `week8-code-optimization/`
- `week9-object-oriented-code/`
- `week10-code-generation/`
- `week11-error-handling/`
