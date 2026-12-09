# Zara compiler front-end (Python 3.8+, no dependencies)

| Week | File | What it does |
|------|------|--------------|
| 1 | `zara_symbols.py` | Scoped symbol table: add / update / search / retrieve |
| 2 | `zara_lexer.py`   | Regex lexer + lexical error detection |
| 3 | `zara_parser.py`  | Recursive descent parser (grammar in the file header) |

    python main.py all                       # run every demo
    python main.py symtable                  # Week 1
    python main.py lex samples/valid.zara    # Week 2
    python main.py parse samples/valid.zara --ast   # Week 3
    python -m unittest test_zara -v          # unit tests

Zara's only operators are `= == * / - >` (no `+` or `<`), so `+` is reported as a lexical error.
