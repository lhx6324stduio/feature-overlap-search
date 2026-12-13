"""Check the comparison logic of compare_results.py and its command line."""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import brute_force
import compare_results
from compare_results import ROOT, compare, first_difference, unexpected_overlaps

# compare() and unexpected_overlaps() only read the query IDs.
QUERIES = [("Q1", frozenset()), ("Q2", frozenset()), ("Q3", frozenset())]


class FirstDifferenceTest(unittest.TestCase):
    def test_identical_results(self):
        results = [("R1", 3), ("R2", 2)]
        self.assertIsNone(first_difference(results, list(results)))

    def test_both_empty(self):
        self.assertIsNone(first_difference([], []))

    def test_reports_the_first_of_several_differences(self):
        left = [("R1", 3), ("R2", 2), ("R3", 2), ("R4", 1)]
        right = [("R1", 3), ("R3", 2), ("R2", 2), ("R4", 1)]
        self.assertEqual(first_difference(left, right), (2, ("R2", 2), ("R3", 2)))

    def test_same_reference_with_another_overlap(self):
        self.assertEqual(first_difference([("R1", 3)], [("R1", 2)]), (1, ("R1", 3), ("R1", 2)))

    def test_shorter_result_differs_at_its_first_missing_rank(self):
        left = [("R1", 3), ("R2", 2)]
        self.assertEqual(first_difference(left, left[:1]), (2, ("R2", 2), None))
        self.assertEqual(first_difference([], left), (1, None, ("R1", 3)))


class CompareTest(unittest.TestCase):
    def test_reports_only_differing_queries_with_both_results(self):
        left = [[("R1", 2), ("R2", 1)], [], [("R3", 1), ("R4", 1)]]
        right = [[("R1", 2), ("R2", 1)], [], [("R3", 1), ("R5", 1)]]
        self.assertEqual(compare(QUERIES, left, right), [("Q3", 2, left[2], right[2])])

    def test_unexpected_overlaps_lists_queries_off_the_expected_sequence(self):
        results = [[("R1", 2), ("R2", 1)], [("R1", 2)], [("R3", 2), ("R4", 1)]]
        self.assertEqual(unexpected_overlaps(QUERIES, results, [2, 1]), [("Q2", [2])])


class CommandLineTest(unittest.TestCase):
    """Run the script on a tiny data directory with one tie at rank 2."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = Path(folder.name)
        (self.data_dir / "reference.tsv").write_text(
            "ref_id\tfeatures\nR2\ta,b\nR1\ta,b\nR3\ta,b,c\n",
            encoding="utf-8", newline="\n")
        (self.data_dir / "queries.tsv").write_text(
            "query_id\tfeatures\nQ1\ta,b,c\nQ2\tz\n",
            encoding="utf-8", newline="\n")

    def run_main(self, *options):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = compare_results.main(["--data-dir", str(self.data_dir), *options])
        return status, output.getvalue()

    def test_identical_results_exit_with_0(self):
        status, output = self.run_main("--k", "2", "--algos", "brute", "brute")
        self.assertEqual(status, 0, msg=output)
        self.assertIn("IDENTICAL", output)

    def test_difference_is_reported_and_exits_with_1(self):
        # The right-hand side breaks the tie at rank 2 by descending ID (R2)
        # instead of ascending ID (R1).
        def wrong_search(state, query_features, k):
            matches = brute_force.search(state, query_features, len(state))
            matches.sort(key=lambda match: match[0], reverse=True)
            matches.sort(key=lambda match: -match[1])
            return matches[:k]

        wrong = SimpleNamespace(build=brute_force.build, search=wrong_search)
        with mock.patch.object(compare_results, "load_algorithm",
                               side_effect=[brute_force, wrong]):
            status, output = self.run_main("--k", "2", "--algos", "brute", "index")
        self.assertEqual(status, 1, msg=output)
        self.assertIn("query_id=Q1 first differing rank=2", output)
        self.assertIn("[('R3', 3), ('R1', 2)]", output)
        self.assertIn("[('R3', 3), ('R2', 2)]", output)
        self.assertNotIn("query_id=Q2", output)

    def test_expected_overlaps_are_checked_per_query(self):
        status, output = self.run_main("--k", "2", "--algos", "brute", "brute",
                                       "--expect-overlaps", "3,2")
        # Q1 gives [3, 2]; Q2 matches nothing, so it is off the expected sequence.
        self.assertEqual(status, 1, msg=output)
        self.assertIn("query_id=Q2 overlaps=[]", output)
        self.assertNotIn("query_id=Q1", output)

    def test_script_compares_scan_and_index_on_the_course_example(self):
        command = [sys.executable, str(ROOT / "tests" / "compare_results.py"),
                   "--data-dir", str(ROOT / "examples"), "--k", "4"]
        completed = subprocess.run(command, cwd=ROOT, capture_output=True,
                                   encoding="utf-8", errors="replace")
        self.assertEqual(completed.returncode, 0, msg=completed.stdout + completed.stderr)
        self.assertIn("IDENTICAL: scan and index agree on all 2 queries", completed.stdout)


if __name__ == "__main__":
    unittest.main()
