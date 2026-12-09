
"""Benchmark historical lookups and priority retrieval algorithms."""

import gc
import platform
import random
import statistics
import time
import tracemalloc

from enhanced.analysis import analyze, analyze_top_k
from enhanced.models import PortObservation


DATASET_SIZE = 10000
LOOKUP_COUNT = 1000
TOP_K = 10
REPEATS = 5
RANDOM_SEED = 42


def create_dataset(size):
    """Generate reproducible synthetic observations."""

    rng = random.Random(RANDOM_SEED)

    previous = [
        PortObservation(
            "127.0.0.1",
            port,
            "closed_or_filtered"
        )
        for port in range(1, size + 1)
    ]

    current = [
        PortObservation(
            item.host,
            item.port,
            "open"
        )
        for item in previous
    ]

    rng.shuffle(current)

    return previous, current


def linear_lookup(previous, targets):
    """Retrieve historical statuses using linear search."""

    results = []

    for host, port in targets:
        status = next(
            (
                item.status
                for item in previous
                if item.host == host and item.port == port
            ),
            "unknown"
        )

        results.append(status)

    return results


def dictionary_lookup(previous, targets):
    """Retrieve historical statuses using a dictionary."""

    index = {
        (item.host, item.port): item.status
        for item in previous
    }

    return [
        index.get((host, port), "unknown")
        for host, port in targets
    ]


def measure_time(function, *args):
    """Measure median execution time across repeated runs."""

    durations = []

    for _ in range(REPEATS):
        gc.collect()

        start = time.perf_counter()
        function(*args)
        end = time.perf_counter()

        durations.append(end - start)

    return statistics.median(durations)


def measure_memory(function, *args):
    """Measure peak traced Python memory in KiB."""

    gc.collect()
    tracemalloc.start()

    try:
        function(*args)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    return peak / 1024


def print_comparison(
    title,
    first_name,
    second_name,
    first_function,
    second_function,
    first_args,
    second_args,
):
    """Measure and display two algorithm implementations."""

    first_time = measure_time(
        first_function, *first_args
    )

    second_time = measure_time(
        second_function, *second_args
    )

    first_memory = measure_memory(
        first_function, *first_args
    )

    second_memory = measure_memory(
        second_function, *second_args
    )

    speedup = first_time / second_time

    memory_reduction = (
        (first_memory - second_memory)
        / first_memory
        * 100
    )

    print(f"\n{title}")
    print("-" * 65)

    print(
        f"{'Algorithm':<25}"
        f"{'Time (s)':>15}"
        f"{'Peak (KiB)':>20}"
    )

    print(
        f"{first_name:<25}"
        f"{first_time:>15.6f}"
        f"{first_memory:>20.2f}"
    )

    print(
        f"{second_name:<25}"
        f"{second_time:>15.6f}"
        f"{second_memory:>20.2f}"
    )

    print(f"\nSpeedup: {speedup:.2f}x")
    print(f"Memory reduction: {memory_reduction:.2f}%")


def main():
    """Execute reproducible algorithm benchmarks."""

    previous, current = create_dataset(DATASET_SIZE)

    targets = [
        (item.host, item.port)
        for item in current[:LOOKUP_COUNT]
    ]

    print("=" * 65)
    print("NETWORK EXPOSURE MONITORING - ALGORITHM BENCHMARK")
    print("=" * 65)

    print(f"Python version: {platform.python_version()}")
    print(f"Operating system: {platform.platform()}")
    print(f"Dataset size: {DATASET_SIZE:,}")
    print(f"Historical lookups: {LOOKUP_COUNT:,}")
    print(f"Top-K limit: {TOP_K}")
    print(f"Timing repetitions: {REPEATS}")
    print(f"Random seed: {RANDOM_SEED}")

    # Verify correctness before measuring performance.
    assert linear_lookup(previous, targets) == (
        dictionary_lookup(previous, targets)
    )

    full_results = analyze(previous, current)
    limited_results = analyze_top_k(
        previous, current, TOP_K
    )

    assert limited_results == full_results[:TOP_K]

    print("\nCorrectness verification: PASSED")
    print(f"Total findings: {len(full_results):,}")
    print(f"Top-K findings: {len(limited_results)}")

    del full_results, limited_results

    print_comparison(
        "BENCHMARK 1: HISTORICAL LOOKUPS",
        "Linear search",
        "Dictionary lookup",
        linear_lookup,
        dictionary_lookup,
        (previous, targets),
        (previous, targets),
    )

    print_comparison(
        "BENCHMARK 2: PRIORITY RETRIEVAL",
        "Full analysis",
        "Top-K analysis",
        analyze,
        analyze_top_k,
        (previous, current),
        (previous, current, TOP_K),
    )

    print("\nBenchmark completed successfully.")


if __name__ == "__main__":
    main()
