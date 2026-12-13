"""Sorted-feature index that locates candidates with binary search."""

from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

FeatureRows = Sequence[tuple[str, frozenset[str]]]
Matches = list[tuple[str, int]]


@dataclass(frozen=True, slots=True)
class IndexState:
    """Postings sorted by feature, with a parallel array of reference IDs."""

    features: tuple[str, ...]
    ref_ids: tuple[str, ...]


def build(references: FeatureRows) -> IndexState:
    """Expand every (feature, ref_id) pair and sort the postings by feature."""
    postings = sorted(
        (feature, ref_id)
        for ref_id, features in references
        for feature in features
    )
    return IndexState(
        features=tuple(feature for feature, _ in postings),
        ref_ids=tuple(ref_id for _, ref_id in postings),
    )


def search(state: IndexState, query_features: frozenset[str], k: int) -> Matches:
    """Accumulate overlap scores over binary-searched posting ranges."""
    if k <= 0:
        return []

    scores: dict[str, int] = {}
    features = state.features
    for feature in query_features:
        left = bisect_left(features, feature)
        right = bisect_right(features, feature, left)
        for position in range(left, right):
            ref_id = state.ref_ids[position]
            scores[ref_id] = scores.get(ref_id, 0) + 1

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:k]
