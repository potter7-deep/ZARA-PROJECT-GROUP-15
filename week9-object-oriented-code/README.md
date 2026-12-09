# Week 9 - Object-oriented Zara programs

The Week 5 semantic analyzer and Week 7 IR/runtime already implement class
declarations, inheritance, instance creation, inherited field initialization,
methods, overrides, and virtual dispatch. This week adds a focused OOP report
and executable acceptance tests over that compiler pipeline.

`zara_oop.py` extracts class layouts and resolves visible methods through the
inheritance chain. The sample demonstrates an `Animal`/`Dog` hierarchy and
dispatch through an `Animal` reference.

Run from this folder:

```powershell
python oop_main.py samples\inheritance.zara
python oop_main.py all
python -m unittest test_oop -v
```
