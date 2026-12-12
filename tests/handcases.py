"""Hand-computed search cases shared by the algorithm tests and the CLI tests.

Every expected result below was worked out by hand from the problem statement:
overlap = number of distinct features shared by the query and the reference
object; order by overlap descending, then ref_id ascending (string comparison);
keep at most k matches with a positive overlap.  No implementation was run to
obtain these values.

Features are written the way they appear in a TSV features field, so a case
can contain repeated features ("a,a,b") or an empty field ("").
"""

from typing import NamedTuple


class Case(NamedTuple):
    name: str
    references: list[tuple[str, str]]  # (ref_id, features field)
    queries: list[tuple[str, str]]  # (query_id, features field)
    k: int
    expected: dict[str, list[tuple[str, int]]]  # query_id -> ordered (ref_id, overlap)


def parse_features(field: str) -> frozenset[str]:
    """Turn a features field into a set without going through search_io."""
    return frozenset(feature for feature in field.split(",") if feature)


CASES = [
    # The small example from the course statement.
    # Q1 = {a,b,f,x}: R1 shares a,b -> 2; R2 shares a,b,f -> 3; R3 shares nothing.
    # Q2 = {c,g,z}:   R1 shares c -> 1;   R2 shares nothing;    R3 shares c,g -> 2.
    Case(
        name="course_example",
        references=[("R1", "a,b,c,d"), ("R2", "a,b,f"), ("R3", "c,d,g")],
        queries=[("Q1", "a,b,f,x"), ("Q2", "c,g,z")],
        k=4,
        expected={"Q1": [("R2", 3), ("R1", 2)], "Q2": [("R3", 2), ("R1", 1)]},
    ),
    # A repeated feature counts once.  As sets: R1 = {a,b}, R2 = {a,c}, R3 = {b}.
    # Q1 = {a}:   R1 -> 1, R2 -> 1, R3 -> 0.
    # Q2 = {a,b}: R1 -> 2, R2 -> 1, R3 -> 1.
    # Counting repeats would give R3 more than 1 point for Q2 and move it up.
    Case(
        name="duplicate_features",
        references=[("R1", "a,a,b"), ("R2", "a,c,c,c"), ("R3", "b,b,b,b")],
        queries=[("Q1", "a,a,a"), ("Q2", "b,a,b")],
        k=4,
        expected={"Q1": [("R1", 1), ("R2", 1)], "Q2": [("R1", 2), ("R2", 1), ("R3", 1)]},
    ),
    # Equal overlaps are ordered by ref_id.  Q1 = {a,b}: R1, R2 and R3 all share
    # a,b -> 2; R4 shares a -> 1.  The reference table lists them as R3, R4, R1,
    # R2, so the output has to be reordered.
    Case(
        name="tie_sorted_by_ref_id",
        references=[("R3", "a,b"), ("R4", "a"), ("R1", "a,b,c"), ("R2", "b,a")],
        queries=[("Q1", "a,b")],
        k=4,
        expected={"Q1": [("R1", 2), ("R2", 2), ("R3", 2), ("R4", 1)]},
    ),
    # IDs are compared as strings: "R10" < "R2" because '1' < '2' at the second
    # character.  All three objects share a -> 1.
    Case(
        name="ref_id_compared_as_string",
        references=[("R2", "a"), ("R10", "a"), ("R1", "a")],
        queries=[("Q1", "a")],
        k=4,
        expected={"Q1": [("R1", 1), ("R10", 1), ("R2", 1)]},
    ),
    # A tie at rank k.  k = 2 and Q1 = {a,b,c}: R1 -> 3; R3, R4, R5 -> 2; R2 -> 0.
    # Rank 1 is R1.  Rank 2 goes to the smallest ID among the three tied
    # objects, R3, although R5 and R4 come first in the reference table.
    Case(
        name="tie_at_kth_place",
        references=[("R5", "a,b"), ("R4", "a,b"), ("R1", "a,b,c"), ("R3", "a,b"), ("R2", "x")],
        queries=[("Q1", "a,b,c")],
        k=2,
        expected={"Q1": [("R1", 3), ("R3", 2)]},
    ),
    # No reference object shares a feature with the query, so the query has no
    # matches and the result file holds only the header.
    Case(
        name="no_match",
        references=[("R1", "a,b"), ("R2", "c")],
        queries=[("Q1", "x,y")],
        k=4,
        expected={"Q1": []},
    ),
    # Empty feature sets.  R1 has no features and can never score.  Q1 has no
    # features and matches nothing.  Q2 = {a}: only R2 -> 1, which also shows
    # that an empty result does not disturb the next query.
    Case(
        name="empty_features",
        references=[("R1", ""), ("R2", "a")],
        queries=[("Q1", ""), ("Q2", "a")],
        k=4,
        expected={"Q1": [], "Q2": [("R2", 1)]},
    ),
    # Fewer than k positive matches.  k = 4 and Q1 = {a,b}: R1 -> 1, R2 -> 2,
    # R3 -> 0, R4 -> 0.  Only two rows come out; zero scores never fill the list.
    Case(
        name="fewer_than_k",
        references=[("R1", "a"), ("R2", "a,b"), ("R3", "c"), ("R4", "d")],
        queries=[("Q1", "a,b")],
        k=4,
        expected={"Q1": [("R2", 2), ("R1", 1)]},
    ),
    # Features match as whole strings.  Q1 = {ab,abcd}: R1 = {a,ab,abc} shares
    # only ab -> 1; R2 = {ab} -> 1; R3 = {b} -> 0; R4 = {abcde} -> 0.
    Case(
        name="similar_feature_names",
        references=[("R1", "a,ab,abc"), ("R2", "ab"), ("R3", "b"), ("R4", "abcde")],
        queries=[("Q1", "ab,abcd")],
        k=4,
        expected={"Q1": [("R1", 1), ("R2", 1)]},
    ),
    # Results follow the order of the query file, not the order of query IDs.
    Case(
        name="query_order_preserved",
        references=[("R1", "a"), ("R2", "b")],
        queries=[("Q9", "b"), ("Q1", "a")],
        k=4,
        expected={"Q9": [("R2", 1)], "Q1": [("R1", 1)]},
    ),
]
