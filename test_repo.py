"""Repository-level checks: the copies shared between week folders must not drift apart."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEEKS = sorted(p for p in ROOT.glob("week*-*") if p.is_dir())


class SharedCopiesTests(unittest.TestCase):
    def test_paths_helper_identical(self):
        copies = {p.name: (p / "_paths.py").read_text() for p in WEEKS if (p / "_paths.py").exists()}
        self.assertGreaterEqual(len(copies), 3)
        self.assertEqual(len(set(copies.values())), 1, f"_paths.py differs between {list(copies)}")

    def test_valid_sample_identical(self):
        copies = {p.name: (p / "samples" / "valid.zara").read_text()
                  for p in WEEKS if (p / "samples" / "valid.zara").exists()}
        self.assertGreaterEqual(len(copies), 4)
        self.assertEqual(len(set(copies.values())), 1, f"valid.zara differs between {list(copies)}")

    def test_invalid_samples_identical(self):
        for n in range(1, 6):
            copies = {p.name: (p / "samples" / f"invalid{n}.zara").read_text()
                      for p in WEEKS if (p / "samples" / f"invalid{n}.zara").exists()}
            self.assertEqual(len(copies), 2)
            self.assertEqual(len(set(copies.values())), 1, f"invalid{n}.zara differs: {list(copies)}")

    def test_no_leftover_combined_folder(self):
        self.assertFalse((ROOT / "week1-4").exists())


if __name__ == "__main__":
    unittest.main()
