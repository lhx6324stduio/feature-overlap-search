"""Check each search implementation through the shared build/search interface.

Every implementation must return the hand-computed answers in handcases.py.
scan and index are also compared with the brute-force reference on many small
random inputs, where ties and empty sets are frequent.  The last test class
feeds deliberately wrong implementations to the hand-computed cases to confirm
that the cases can detect the mistakes they were written for.
"""

import random
import unittest

import brute_force
from compare_results import load_algorithm
from handcases import CASES, parse_features


def run_case(algorithm, case):
    """Yield (query_id, matches) for every query of one hand-computed case."""
    references = [(ref_id, parse_features(field)) for ref_id, field in case.references]
    state = algorithm.build(references)
    for query_id, field in case.queries:
        yield query_id, algorithm.search(state, parse_features(field), case.k)


def failing_cases(algorithm):
    """Return the names of the hand-computed cases that `algorithm` gets wrong."""
    return {
        case.name for case in CASES
        if any(matches != case.expected[query_id] for query_id, matches in run_case(algorithm, case))
    }


class HandComputedCases:
    """Tests shared by every implementation; one test_<case name> per case."""

    algorithm_name = ""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.algorithm = load_algorithm(cls.algorithm_name)

    def check_case(self, case):
        for query_id, matches in run_case(self.algorithm, case):
            with self.subTest(query=query_id):
                self.assertEqual(matches, case.expected[query_id])

    def test_build_keeps_references_unchanged(self):
        references = [("R2", parse_features("a,b")), ("R1", parse_features("b,c")),
                      ("R3", parse_features(""))]
        snapshot = list(references)
        state = self.algorithm.build(references)
        self.algorithm.search(state, parse_features("b"), 4)
        self.assertEqual(references, snapshot)

    def test_state_is_reusable_across_queries(self):
        references = [("R1", parse_features("a,b")), ("R2", parse_features("b,c"))]
        state = self.algorithm.build(references)
        first = self.algorithm.search(state, parse_features("a,b"), 4)
        self.algorithm.search(state, parse_features("c"), 4)
        self.assertEqual(first, [("R1", 2), ("R2", 1)])
        self.assertEqual(self.algorithm.search(state, parse_features("a,b"), 4), first)


def _case_test(case):
    def test(self):
        self.check_case(case)
    return test


for _case in CASES:
    setattr(HandComputedCases, f"test_{_case.name}", _case_test(_case))


class AgainstBruteForce:
    """Compare with the brute-force reference on small random inputs."""

    def test_random_inputs_match_brute_force(self):
        rng = random.Random(2026)
        alphabet = "abcdefgh"
        for round_number in range(300):
            # IDs such as R7, R12, R3 in random order: string order differs from
            # both numeric order and input order.
            numbers = rng.sample(range(1, 40), rng.randint(0, 12))
            references = [
                (f"R{number}", frozenset(rng.sample(alphabet, rng.randint(0, 5))))
                for number in numbers
            ]
            k = rng.randint(1, 6)
            state = self.algorithm.build(references)
            reference_state = brute_force.build(references)
            for _ in range(5):
                query = frozenset(rng.sample(alphabet, rng.randint(0, 5)))
                self.assertEqual(
                    self.algorithm.search(state, query, k),
                    brute_force.search(reference_state, query, k),
                    msg=f"round={round_number} k={k} query={sorted(query)} "
                        f"references={[(ref_id, sorted(features)) for ref_id, features in references]}",
                )


class BruteForceTest(HandComputedCases, unittest.TestCase):
    algorithm_name = "brute"


class ScanTest(HandComputedCases, AgainstBruteForce, unittest.TestCase):
    algorithm_name = "scan"


class IndexTest(HandComputedCases, AgainstBruteForce, unittest.TestCase):
    algorithm_name = "index"


class _WrongSearch:
    """A brute-force search with one deliberate mistake."""

    build = staticmethod(brute_force.build)

    def __init__(self, shares=None, keep_zero=False, sort_key=None, cut_before_sort=False):
        self.shares = shares or (lambda query, features: len(query & features))
        self.keep_zero = keep_zero
        self.sort_key = sort_key or (lambda match: (-match[1], match[0]))
        self.cut_before_sort = cut_before_sort

    def search(self, state, query_features, k):
        query = frozenset(query_features)
        matches = [(ref_id, self.shares(query, features)) for ref_id, features in state]
        if not self.keep_zero:
            matches = [match for match in matches if match[1] > 0]
        if self.cut_before_sort:
            matches = matches[:k]
        matches.sort(key=self.sort_key)
        return matches[:k]


def _prefix_shares(query, features):
    return sum(any(feature.startswith(wanted) for feature in features) for wanted in query)


class HandCasesDetectMistakesTest(unittest.TestCase):
    """Each typical mistake must fail the case that was written to catch it."""

    def assert_detected(self, wrong, *case_names):
        failed = failing_cases(wrong)
        for name in case_names:
            self.assertIn(name, failed)

    def test_ties_left_in_input_order(self):
        wrong = _WrongSearch(sort_key=lambda match: -match[1])
        self.assert_detected(wrong, "tie_sorted_by_ref_id", "tie_at_kth_place")

    def test_ids_compared_as_numbers(self):
        wrong = _WrongSearch(sort_key=lambda match: (-match[1], int(match[0][1:])))
        self.assert_detected(wrong, "ref_id_compared_as_string")

    def test_first_k_candidates_kept_before_sorting(self):
        wrong = _WrongSearch(cut_before_sort=True)
        self.assert_detected(wrong, "tie_at_kth_place")

    def test_zero_overlap_objects_fill_the_list(self):
        wrong = _WrongSearch(keep_zero=True)
        self.assert_detected(wrong, "no_match", "empty_features", "fewer_than_k")

    def test_prefix_counted_as_match(self):
        wrong = _WrongSearch(shares=_prefix_shares)
        self.assert_detected(wrong, "similar_feature_names")

    def test_correct_reference_fails_no_case(self):
        self.assertEqual(failing_cases(brute_force), set())


if __name__ == "__main__":
    unittest.main()
