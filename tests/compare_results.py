"""Compare the ordered results of two search implementations on one data directory.

    python tests/compare_results.py --data-dir student_data/01_search/medium_10k --k 4

The directory must hold reference.tsv and queries.tsv.  By default the script
compares algorithms/scan.py with algorithms/index.py.  For every query whose
results differ it prints the query ID, the first rank that differs and both
result lists.

Two optional checks do not rely on the two algorithms agreeing:

    --algos brute index            compare against the brute-force reference in tests/
    --expect-overlaps 28,20,12,6   require this overlap sequence for every query
                                   (the README of each course data set states it)

Exit status: 0 when every check passes, 1 otherwise.
"""

import argparse
import sys
from importlib import import_module
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
for folder in (TESTS, ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


def load_algorithm(name):
    """Return algorithms.scan or algorithms.index, or the reference for 'brute'."""
    return import_module("brute_force" if name == "brute" else f"algorithms.{name}")


def run_queries(algorithm, references, queries, k):
    """Build once, then return one ordered match list per query."""
    state = algorithm.build(references)
    return [
        [tuple(match) for match in algorithm.search(state, features, k)]
        for _, features in queries
    ]


def first_difference(left, right):
    """Return (rank, left_match, right_match) at the first differing rank, or None.

    Ranks start at 1.  A side that has no match at that rank is reported as None.
    """
    for position in range(max(len(left), len(right))):
        left_match = left[position] if position < len(left) else None
        right_match = right[position] if position < len(right) else None
        if left_match != right_match:
            return position + 1, left_match, right_match
    return None


def compare(queries, left_results, right_results):
    """Return (query_id, first differing rank, left, right) for each differing query."""
    differences = []
    for (query_id, _), left, right in zip(queries, left_results, right_results):
        difference = first_difference(left, right)
        if difference is not None:
            differences.append((query_id, difference[0], left, right))
    return differences


def unexpected_overlaps(queries, results, expected):
    """Return (query_id, overlaps) for each query whose overlaps are not `expected`."""
    unexpected = []
    for (query_id, _), matches in zip(queries, results):
        overlaps = [overlap for _, overlap in matches]
        if overlaps != expected:
            unexpected.append((query_id, overlaps))
    return unexpected


def overlap_list(text):
    try:
        return [int(part) for part in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected integers separated by commas") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compare the ordered search results of two implementations."
    )
    parser.add_argument("--data-dir", type=Path, required=True,
                        help="directory holding reference.tsv and queries.tsv")
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--algos", nargs=2, default=["scan", "index"],
                        choices=["scan", "index", "brute"], metavar="ALGO",
                        help="the two implementations to compare (default: scan index)")
    parser.add_argument("--expect-overlaps", type=overlap_list, metavar="N,N,...",
                        help="overlap sequence that every query must produce")
    args = parser.parse_args(argv)
    if args.k < 1:
        parser.error("--k must be a positive integer")

    from search_io import read_queries, read_references

    references = read_references(args.data_dir / "reference.tsv")
    queries = read_queries(args.data_dir / "queries.tsv")
    print(f"{args.data_dir}: {len(references)} references, {len(queries)} queries, k={args.k}")

    left_name, right_name = args.algos
    results = []
    for name in args.algos:
        results.append(run_queries(load_algorithm(name), references, queries, args.k))
        print(f"{name}: {sum(len(matches) for matches in results[-1])} result rows", flush=True)

    passed = True

    differences = compare(queries, *results)
    if differences:
        passed = False
        print(f"DIFFERENT: {left_name} and {right_name} disagree on "
              f"{len(differences)} of {len(queries)} queries")
        width = max(len(left_name), len(right_name))
        for query_id, rank, left, right in differences:
            print(f"query_id={query_id} first differing rank={rank}")
            print(f"  {left_name:<{width}}: {left}")
            print(f"  {right_name:<{width}}: {right}")
    else:
        print(f"IDENTICAL: {left_name} and {right_name} agree on all {len(queries)} queries")

    if args.expect_overlaps is not None:
        for name, algorithm_results in zip(args.algos, results):
            unexpected = unexpected_overlaps(queries, algorithm_results, args.expect_overlaps)
            if unexpected:
                passed = False
                print(f"UNEXPECTED: {name} overlaps differ from {args.expect_overlaps} "
                      f"on {len(unexpected)} of {len(queries)} queries")
                for query_id, overlaps in unexpected:
                    print(f"query_id={query_id} overlaps={overlaps}")
            else:
                print(f"EXPECTED: {name} overlaps are {args.expect_overlaps} "
                      f"for all {len(queries)} queries")

    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
