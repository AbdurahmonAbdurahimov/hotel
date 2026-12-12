"""P12c Step 5: tests for version vector comparison and advancement."""
from __future__ import annotations

import unittest

from hotel_booking.reservations.versions import Comparison, advance, compare


class VersionVectorTests(unittest.TestCase):
    def test_equal_vectors_compare_as_same(self) -> None:
        self.assertEqual(Comparison.SAME, compare({}, {}))
        self.assertEqual(Comparison.SAME, compare({"A": 1}, {"A": 1}))
        self.assertEqual(Comparison.SAME, compare({"A": 0}, {}))

    def test_a_strictly_behind_vector_compares_as_older(self) -> None:
        self.assertEqual(Comparison.OLDER, compare({}, {"A": 1}))
        self.assertEqual(Comparison.OLDER, compare({"A": 1}, {"A": 2}))
        self.assertEqual(Comparison.OLDER, compare({"A": 1}, {"A": 1, "B": 1}))

    def test_a_strictly_ahead_vector_compares_as_newer(self) -> None:
        self.assertEqual(Comparison.NEWER, compare({"A": 2}, {"A": 1}))
        self.assertEqual(Comparison.NEWER, compare({"A": 1, "B": 1}, {"A": 1}))

    def test_incomparable_vectors_clash_and_advance_merges_and_increments(self) -> None:
        self.assertEqual(Comparison.CLASH, compare({"B": 1}, {"A": 1}))
        self.assertEqual(Comparison.CLASH, compare({"A": 2, "B": 1}, {"A": 1, "B": 2}))
        self.assertEqual({"A": 1}, advance({}, {}))
        self.assertEqual({"A": 3, "B": 2}, advance({"A": 1, "B": 2}, {"A": 2, "B": 1}))


if __name__ == "__main__":
    unittest.main()
