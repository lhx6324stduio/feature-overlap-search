"""Direct-scan baseline for the top-k feature-overlap search.

``build`` returns the reference records in their input order and adds no index
structure, so it pays only the O(N) cost of materialising the state. ``search``
scores every reference against the query with a set intersection, drops the
zero-overlap references and returns at most ``k`` matches ordered by overlap
descending and ``ref_id`` ascending.

Cost model (N references, M positive candidates for one query, m the smaller of
the query feature count and the reference feature count):

- ``build``: O(N) time and O(N) pointers, because only the input records are
  stored; the course input already provides feature sets as frozensets.
- ``search``: O(sum_r min(|Q|, |F_r|)) set-intersection time, i.e. O(N * m) in
  the worst case; ranking the M positive candidates is O(M log M) with a full
  sort, or O(M log k) with the bounded selection used below; slicing the answer
  costs O(k).
- No state is carried between queries, so a batch of q queries costs
  O(q * N * m) in total.
"""

from collections.abc import Iterable
from heapq import nsmallest

#: One ranked match: the reference identifier and its shared-feature count.
Match = tuple[str, int]

#: Reusable preprocessing state: the reference records in input order.
ScanState = tuple[tuple[str, frozenset[str]], ...]


def build(references: Iterable[tuple[str, frozenset[str]]]) -> ScanState:
    """Return the reusable scan state: the input records in their original order.

    The baseline needs no lookup structure, so building only materialises the
    input records into a tuple and keeps their order. Records that already carry
    a frozenset are kept as the same objects instead of being re-created, which
    makes build O(N) with a tiny constant and leaves the loaded data as the only
    meaningful memory cost; a mutable feature set would be frozen defensively.
    """
    records: list[tuple[str, frozenset[str]]] = []
    for record in references:
        ref_id, features = record
        if isinstance(features, frozenset):
            records.append(record)
        else:
            records.append((ref_id, frozenset(features)))
    return tuple(records)


def search(state: ScanState, query_features: Iterable[str], k: int) -> list[Match]:
    """Return up to ``k`` ``(ref_id, overlap)`` matches for one query.

    Every reference is scored exactly once; zero scores are discarded, the
    remaining candidates are ordered by ``(-overlap, ref_id)`` and truncated to
    ``k``. A query with no features, or no reference sharing a feature, yields
    an empty list.
    """
    if k < 1:
        return []

    query = frozenset(query_features)
    if not query:
        return []

    # Negated scores keep the ordering tuples directly comparable, so both the
    # full sort and the bounded selection can run without a key function.
    candidates: list[tuple[int, str]] = []
    append = candidates.append
    for ref_id, features in state:
        overlap = len(query & features)
        if overlap:
            append((-overlap, ref_id))

    if not candidates:
        return []
    if len(candidates) > k:
        candidates = nsmallest(k, candidates)
    else:
        candidates.sort()

    return [(ref_id, -negated_overlap) for negated_overlap, ref_id in candidates]
