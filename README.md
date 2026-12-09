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
| `week1-symbol-table/` | Symbol table | Scoped symbol table: add / update / search / retrieve (`zara_symbols.py`) |
| `week2-lexical-analysis/` | Lexical analysis | Regex lexer with lexical error detection (`zara_lexer.py`) |
| `week3-recursive-descent-parser/` | Top-down parsing | Recursive-descent parser; builds the AST used by later weeks (`zara_parser.py`) |
| `week4-bottom-up-parser/` | Bottom-up parsing | Table-driven SLR(1) shift-reduce parser that reports and resolves grammar conflicts (`zara_lr_parser.py`) |
| `week5-semantic-analysis/` | Semantic analysis | Type checking, name resolution, call/return/class checks (`ztypes.py`, `zara_semantic.py`) |
| `week6-syntax-directed-translation/` | Syntax-directed translation | Attribute-based translation of the AST (`zara_sdt.py`) |
| `week7-intermediate-representation/` | Intermediate code | Three-address code generator plus an interpreter to run it (`zara_ir.py`, `ir_interpreter.py`) |
| `week8-code-optimization/` | Code optimization | Constant folding, dead-code removal, and loop-invariant code motion (`zara_optimizer.py`) |
| `week9-object-oriented-code/` | Object-oriented code | Class hierarchy report and tests for inheritance, object creation, and method dispatch (`zara_oop.py`) |

## Running the tests

    python zara.py test        # everything

Or one folder at a time:

    cd week1-symbol-table && python -m unittest test_symbols
    cd week2-lexical-analysis && python -m unittest test_lexer
    cd week3-recursive-descent-parser && python -m unittest test_parser
    cd week4-bottom-up-parser && python -m unittest test_lr_parser
    cd week5-semantic-analysis && python -m unittest test_semantic
    cd week6-syntax-directed-translation && python -m unittest test_sdt
    cd week7-intermediate-representation && python -m unittest test_ir
    cd week8-code-optimization && python -m unittest test_optimizer
    cd week9-object-oriented-code && python -m unittest test_oop

## Upcoming folders

Each later weekly assignment goes in its own folder:

- `week10-code-generation/`
- `week11-error-handling/`
