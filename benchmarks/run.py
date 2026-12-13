"""Benchmark the scan and index implementations using the same TSV inputs."""

import argparse
import csv
import gc
import hashlib
import os
import platform
import shlex
import subprocess
import sys
import tracemalloc
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from algorithms import index, scan
from search_io import read_queries, read_references

ALGORITHMS = (scan, index)
METRICS = ("build_ns", "query_ns", "build_peak_bytes", "query_peak_bytes")
SOURCE_FILES = (
    "benchmarks/run.py",
    "algorithms/scan.py",
    "algorithms/index.py",
    "search_io.py",
)


def query_batch(algorithm, state, queries, k):
    # Release each result after it is returned, as in the streaming CLI.
    for _, features in queries:
        algorithm.search(state, features, k)


def measure_time(algorithm, references, queries, k):
    gc.collect()
    start = perf_counter_ns()
    state = algorithm.build(references)
    built = perf_counter_ns()
    query_batch(algorithm, state, queries, k)
    queried = perf_counter_ns()
    return built - start, queried - built


def measure_memory(algorithm, references, queries, k):
    gc.collect()
    # Inputs are already loaded and kept alive throughout this pass.
    tracemalloc.start()
    try:
        baseline, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        state = algorithm.build(references)
        build_peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.reset_peak()
        query_batch(algorithm, state, queries, k)
        query_peak = tracemalloc.get_traced_memory()[1]
        return build_peak - baseline, query_peak - baseline
    finally:
        tracemalloc.stop()


def collect_samples(references, queries, k, repeat):
    samples = {algorithm.__name__: [] for algorithm in ALGORITHMS}
    # Complete all timings before starting the higher-overhead memory passes.
    for measure in (measure_time, measure_memory):
        for run in range(repeat):
            order = ALGORITHMS if run % 2 == 0 else ALGORITHMS[::-1]
            for algorithm in order:
                values = measure(algorithm, references, queries, k)
                runs = samples[algorithm.__name__]
                if measure is measure_time:
                    runs.append(values)
                else:
                    runs[run] += values
    return samples


def code_version():
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"

    # Include actual source contents so unstaged changes and Git-free copies
    # can be identified too. Normalize line endings across platforms.
    digest = hashlib.sha256()
    for name in SOURCE_FILES:
        source = (ROOT / name).read_text(encoding="utf-8")
        digest.update(name.encode("utf-8") + b"\0" + source.encode("utf-8") + b"\0")
    return commit, digest.hexdigest()


def result_rows(samples):
    for module, runs in samples.items():
        algorithm = module.rsplit(".", 1)[-1]
        for run, values in enumerate(runs, start=1):
            yield (algorithm, "run", run, *values)
        for statistic in (min, median, max):
            yield (
                algorithm,
                statistic.__name__,
                "",
                *(statistic(values) for values in zip(*runs)),
            )


def write_tsv(path, samples, metadata):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", dir=path.parent, encoding="utf-8", newline="", delete=False
        ) as destination:
            temporary_path = Path(destination.name)
            writer = csv.writer(destination, delimiter="\t", lineterminator="\n")
            writer.writerow(("algorithm", "statistic", "run", *METRICS, *metadata))
            for row in result_rows(samples):
                writer.writerow((*row, *metadata.values()))
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, required=True,
        help="directory containing reference.tsv and queries.tsv",
    )
    parser.add_argument("--k", type=positive_int, default=4)
    parser.add_argument("--repeat", type=positive_int, default=3)
    parser.add_argument("--out", type=Path, required=True, help="output TSV path")
    args = parser.parse_args()

    reference_path = args.data_dir / "reference.tsv"
    query_path = args.data_dir / "queries.tsv"
    if args.out.resolve() in (reference_path.resolve(), query_path.resolve()):
        parser.error("--out must differ from the input TSV paths")
    if tracemalloc.is_tracing():
        parser.error("disable pre-enabled tracemalloc to benchmark elapsed time")

    try:
        references = read_references(reference_path)
        queries = read_queries(query_path)
        commit, source_sha256 = code_version()
        quote_command = subprocess.list2cmdline if os.name == "nt" else shlex.join
        metadata = {
            "data_dir": str(args.data_dir),
            "references": len(references),
            "queries": len(queries),
            "k": args.k,
            "repeat": args.repeat,
            "python": f"{platform.python_implementation()} {platform.python_version()}",
            "platform": platform.platform(),
            "processor": platform.processor() or platform.machine(),
            "logical_cpus": os.cpu_count(),
            "python_hash_seed": os.environ.get("PYTHONHASHSEED", "random"),
            "git_head": commit,
            "source_sha256": source_sha256,
            "command": quote_command(["python", *sys.argv]),
        }
        print(
            f"{args.data_dir}: {len(references)} references, {len(queries)} queries, "
            f"k={args.k}, repeat={args.repeat}",
            flush=True,
        )
        samples = collect_samples(references, queries, args.k, args.repeat)
        write_tsv(args.out, samples, metadata)
    except (OSError, ValueError) as error:
        parser.exit(status=1, message=f"{parser.prog}: {error}\n")

    for algorithm, statistic, _, build, query, build_peak, query_peak in result_rows(samples):
        if statistic == "median":
            print(f"{algorithm} median: build {build} ns, query {query} ns, "
                  f"build peak {build_peak} B, query peak {query_peak} B")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
