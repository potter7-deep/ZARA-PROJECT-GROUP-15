# Week 5 - Semantic analysis

| File | Purpose |
|------|---------|
| `ztypes.py` | Type representation. Original `Type`, constants and constructors kept; added `ANY`, `PRIMITIVES`, `is_assignable`, `unify`, `common_numeric`, `builtin_method`, ... |
| `zara_semantic.py` | `SemanticAnalyzer`: scope, type and call checks using the Week 1 `SymbolTable` |
| `semantic_main.py` | Command-line demo |
| `test_semantic.py` | Unit tests |
| `samples/` | `valid.zara` and six `sem_error*.zara` files with several errors each |

Checks: undeclared / redeclared names, unknown types and base classes, operand types,
assignment compatibility (int widens to float, never the reverse), call arguments,
conditions, return types and missing returns, class members, array indexing, constant division by zero.

After an error an expression gets type `error`, which suppresses follow-up messages.
The AST is annotated (`.ztype`, `.binding`, `.symbol`, `.sig`, `.call_kind`) for weeks 6 and 7.

    python semantic_main.py all
    python semantic_main.py samples/valid.zara --symbols --types
    python -m unittest test_semantic -v
