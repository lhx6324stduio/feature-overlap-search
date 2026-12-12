"""Brute-force reference implementation used only by the tests.

It follows the problem statement literally and shares no code with
algorithms/scan.py or algorithms/index.py, so it can expose a mistake that
both of them make.  It offers the same build/search interface.
"""


def build(references):
    return [(ref_id, frozenset(features)) for ref_id, features in references]


def search(state, query_features, k):
    query = frozenset(query_features)
    matches = []
    for ref_id, features in state:
        overlap = len(query & features)
        if overlap > 0:
            matches.append((ref_id, overlap))
    matches.sort(key=lambda match: (-match[1], match[0]))
    return matches[:k]
