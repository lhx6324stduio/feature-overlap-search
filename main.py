"""Command-line entry point for the feature-overlap search tool."""

import argparse
from collections.abc import Sequence
from importlib import import_module
from pathlib import Path

from search_io import read_queries, read_references, write_results


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a positive integer") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find reference objects by shared feature count.")
    commands = parser.add_subparsers(required=True)
    search = commands.add_parser("search", help="find the top-k matches for each query")
    search.add_argument("--db", type=Path, required=True, help="reference TSV file")
    search.add_argument("--query", type=Path, required=True, help="query TSV file")
    search.add_argument("--algo", choices=("scan", "index"), default="scan")
    search.add_argument("--k", type=positive_int, default=4)
    search.add_argument("--out", type=Path, required=True, help="output TSV file")
    args = parser.parse_args(argv)

    module_name = f"algorithms.{args.algo}"
    try:
        algorithm = import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name not in {"algorithms", module_name}:
            raise
        search.error(f"the {args.algo!r} algorithm is not available (missing {module_name})")

    try:
        if args.out.exists() and args.out.is_dir():
            raise IsADirectoryError(f"{args.out}: output path is a directory")
        if args.out.resolve() in {args.db.resolve(), args.query.resolve()}:
            raise ValueError("the output path must differ from both input paths")
        references = read_references(args.db)
        queries = read_queries(args.query)
        state = algorithm.build(references)
        results = (
            (query_id, algorithm.search(state, features, args.k))
            for query_id, features in queries
        )
        write_results(args.out, results)
    except (OSError, ValueError) as exc:
        search.error(str(exc))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
