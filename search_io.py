"""Read search input and write ranked results in the course TSV format."""

import csv
from collections.abc import Iterable
from pathlib import Path
from tempfile import NamedTemporaryFile

FeatureRows = list[tuple[str, frozenset[str]]]
Matches = list[tuple[str, int]]


def _read_features(path: str | Path, id_column: str) -> FeatureRows:
    rows: FeatureRows = []
    seen_ids: set[str] = set()

    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter="\t", strict=True)
        try:
            if next(reader, None) != [id_column, "features"]:
                raise ValueError(f"{path}: expected TSV header '{id_column}\tfeatures'")

            for row in reader:
                if not row:
                    continue
                if len(row) != 2:
                    raise ValueError(f"{path}:{reader.line_num}: expected a nonempty {id_column} and a features field")

                record_id = row[0].strip()
                feature_field = row[1]
                if not record_id:
                    raise ValueError(f"{path}:{reader.line_num}: expected a nonempty {id_column} and a features field")
                if record_id in seen_ids:
                    raise ValueError(f"{path}:{reader.line_num}: duplicate {id_column} {record_id!r}")

                seen_ids.add(record_id)
                features = frozenset(filter(None, map(str.strip, feature_field.split(","))))
                rows.append((record_id, features))
        except csv.Error as exc:
            raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc

    return rows


def read_references(path: str | Path) -> FeatureRows:
    return _read_features(path, "ref_id")


def read_queries(path: str | Path) -> FeatureRows:
    return _read_features(path, "query_id")


def write_results(path: str | Path, results: Iterable[tuple[str, Matches]]) -> None:
    """Write query groups in order and number each group's matches from one."""
    destination = Path(path)
    if destination.exists() and destination.is_dir():
        raise IsADirectoryError(f"{path}: output path is a directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    output = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=destination.parent,
        prefix=".search-", suffix=".tmp", delete=False,
    )
    temporary = Path(output.name)
    try:
        with output:
            writer = csv.writer(output, delimiter="\t", lineterminator="\n")
            writer.writerow(("query_id", "rank", "ref_id", "overlap"))
            for query_id, matches in results:
                for rank, (ref_id, overlap) in enumerate(matches, start=1):
                    writer.writerow((query_id, rank, ref_id, overlap))

        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
