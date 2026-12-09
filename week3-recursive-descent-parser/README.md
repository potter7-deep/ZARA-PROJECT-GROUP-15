# Week 3 - Recursive descent parser

| File | Purpose |
|------|---------|
| `zara_parser.py` | Recursive descent parser (EBNF grammar in the header); builds the AST used by weeks 5-7 |
| `parse_main.py` | Demo: parse a file, optionally print the AST |
| `test_parser.py` | Unit tests (valid and invalid programs) |
| `samples/` | `valid.zara` and `invalid1..5.zara` |

Uses the Week 2 lexer.

    python parse_main.py samples/valid.zara --ast
    python parse_main.py all
    python -m unittest test_parser -v
