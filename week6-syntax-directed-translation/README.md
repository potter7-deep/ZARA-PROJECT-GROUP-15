# Week 6 - Syntax-directed translation

| File | Purpose |
|------|---------|
| `zara_sdt.py` | The syntax-directed definition (see its header) and `SyntaxDirectedTranslator` |
| `sdt_main.py` | Command-line demo (`--sdd` prints the attribute/rule table, `--tree` the annotated tree) |
| `test_sdt.py` | Unit tests |
| `samples/` | `expressions.zara`, `control_flow.zara`, `valid.zara` |

Attributes: `type`, `val` (constant value) and `postfix` are synthesized; `expected` is inherited
and triggers int -> float `Convert` nodes (declarations, assignments, call arguments, returns,
array elements, mixed operands). Integer `/` truncates toward zero.

    python sdt_main.py all
    python sdt_main.py samples/expressions.zara --tree
    python -m unittest test_sdt -v
