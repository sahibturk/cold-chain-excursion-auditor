import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from audit import audit, instant, temperature


class Review(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "input.csv"
        self.summary, self.ledger = audit("shipments.csv", "readings.csv")

    def run_rows(self, rows):
        self.file.write_text("shipment,time,temp_c\n" + rows, encoding="utf-8")
        return audit("shipments.csv", self.file)

    def test_gap_interrupts_high_run(self):
        self.assertEqual(self.summary[0], ("A", 5, 3, 1800, 1200, 600, 0, 0))

    def test_edges_and_cold_pair(self):
        self.assertEqual(self.summary[1], ("B", 3, 2, 1800, 900, 0, 900, 0))

    def test_no_readings(self):
        self.assertEqual(self.summary[2][1:], (0, 0, 3600, 0, 0, 0, 0))

    def test_inclusive_limits(self):
        rows = "A,2026-11-01T10:10Z,8\nA,2026-11-01T10:00Z,2\n"
        self.assertEqual(self.run_rows(rows)[0][0][-1], 600)

    def test_duplicate_in_different_zone(self):
        with self.assertRaises(ValueError):
            self.run_rows("A,2026-11-01T10:00Z,4\nA,2026-11-01T15:30+05:30,5\n")

    def test_missing_offset(self):
        with self.assertRaises(ValueError):
            instant("2026-11-01T10:00")

    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            temperature("NaN")

    def test_late(self):
        with self.assertRaises(ValueError):
            self.run_rows("A,2026-11-01T11:01Z,1\n")

    def test_isolated_point(self):
        self.assertEqual(self.run_rows("A,2026-11-01T10:01Z,12\n")[0][0][1:],
                         (1, 1, 3600, 0, 0, 0, 0))
