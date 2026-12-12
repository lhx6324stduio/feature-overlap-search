"""Run main.py end to end and check the result file row by row.

Each hand-computed case is written to TSV files, searched through the real
command line, and the result file is compared with the expected header, ranks,
reference IDs and overlaps.  Unlike the algorithm tests, this path also covers
reading the input (repeated features, empty fields) and writing the output.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from compare_results import ROOT, load_algorithm
from handcases import CASES

HEADER = ["query_id", "rank", "ref_id", "overlap"]


def write_tsv(path, header, rows):
    lines = ["\t".join(header)] + ["\t".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def read_rows(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()]


def expected_rows(case):
    rows = [HEADER]
    for query_id, _ in case.queries:
        for rank, (ref_id, overlap) in enumerate(case.expected[query_id], start=1):
            rows.append([query_id, str(rank), ref_id, str(overlap)])
    return rows


class CliCases:
    """Tests shared by both --algo values; one test_<case name> per case."""

    algorithm_name = ""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        load_algorithm(cls.algorithm_name)  # fail here if the module is missing

    def run_search(self, db, query, out, *options):
        command = [sys.executable, str(ROOT / "main.py"), "search",
                   "--db", str(db), "--query", str(query),
                   "--algo", self.algorithm_name, "--out", str(out), *options]
        completed = subprocess.run(command, cwd=ROOT, capture_output=True,
                                   encoding="utf-8", errors="replace")
        self.assertEqual(completed.returncode, 0, msg=completed.stderr)
        return read_rows(out)

    def search_tables(self, references, queries, *options):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            write_tsv(folder / "reference.tsv", ["ref_id", "features"], references)
            write_tsv(folder / "queries.tsv", ["query_id", "features"], queries)
            return self.run_search(folder / "reference.tsv", folder / "queries.tsv",
                                   folder / "results.tsv", *options)

    def check_case(self, case):
        rows = self.search_tables(case.references, case.queries, "--k", str(case.k))
        self.assertEqual(rows, expected_rows(case))

    def test_example_files_match_expected_tsv(self):
        examples = ROOT / "examples"
        with tempfile.TemporaryDirectory() as folder:
            rows = self.run_search(examples / "reference.tsv", examples / "queries.tsv",
                                   Path(folder) / "results.tsv", "--k", "4")
        self.assertEqual(rows, read_rows(examples / "expected.tsv"))

    def test_k_defaults_to_4(self):
        # Six objects share the query's only feature; without --k four rows come out.
        references = [(f"R{number}", "a") for number in range(1, 7)]
        rows = self.search_tables(references, [("Q1", "a")])
        self.assertEqual(rows, [HEADER] + [["Q1", str(rank), f"R{rank}", "1"]
                                           for rank in range(1, 5)])


def _case_test(case):
    def test(self):
        self.check_case(case)
    return test


for _case in CASES:
    setattr(CliCases, f"test_{_case.name}", _case_test(_case))


class ScanCliTest(CliCases, unittest.TestCase):
    algorithm_name = "scan"


class IndexCliTest(CliCases, unittest.TestCase):
    algorithm_name = "index"


if __name__ == "__main__":
    unittest.main()
