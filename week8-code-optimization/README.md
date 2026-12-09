# Week 8 - Code optimization

`zara_optimizer.py` optimizes the Week 7 three-address-code `IRProgram` without
changing the original program. It performs:

- constant folding and local constant propagation;
- unreachable-block removal after constant branches;
- dead temporary and local-assignment elimination;
- conservative loop-invariant code motion for safe arithmetic and conversions.

Potentially failing or side-effecting operations are kept. In particular,
division by zero remains a runtime error, and calls, field writes, and array
writes are not removed.

Run from this folder:

```powershell
python opt_main.py samples\optimization.zara --run
python opt_main.py all
python -m unittest test_optimizer -v
```

The demo prints the IR before and after optimization, reports optimization
counts, and runs the optimized program so its final values can be compared.
