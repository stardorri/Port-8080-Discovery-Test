# Algorithm Performance Analysis

## Overview

The network exposure monitoring application uses dictionary-based historical lookups, set-based membership checks, and heap-based priority retrieval to efficiently compare network observations and prioritize investigative findings.

This benchmark evaluates the performance and memory trade-offs associated with these data structures and algorithms.

## Benchmark Environment

| Parameter | Configuration |
|---|---|
| Python version | 3.12.4 |
| Operating system | Windows 11 |
| Observations per snapshot | 10,000 |
| Historical lookups | 1,000 |
| Total scored findings | 10,000 |
| Top-K limit | 10 |
| Timing repetitions | 5 |
| Random seed | 42 |

The benchmark uses synthetic observations rather than live network scans. The application's authorized loopback-only scanning restrictions remain unchanged.

Execution times represent the median of five runs. Peak Python memory allocations are measured separately using `tracemalloc` to avoid introducing memory-tracing overhead into the timing measurements.

## Benchmark 1: Historical Lookups

| Algorithm | Execution Time (s) | Peak Memory (KiB) |
|---|---:|---:|
| Linear search | 0.179081 | 9.24 |
| Dictionary lookup | 0.001026 | 843.70 |

**Measured speedup: 174.53x**

Dictionary-based historical lookups substantially reduced execution time compared with repeated linear searches.

The dictionary implementation constructs an index using host and port combinations as keys, allowing historical observations to be retrieved in average constant time.

This improvement introduces a memory trade-off. Dictionary indexing requires additional memory to store keys and associated values. In this benchmark, the dictionary implementation consumed approximately 834.46 KiB more peak traced memory than linear search.

The additional memory requirement is considered acceptable for this workload given the substantial improvement in lookup performance.

## Benchmark 2: Priority Retrieval

| Algorithm | Execution Time (s) | Peak Memory (KiB) |
|---|---:|---:|
| Full analysis | 0.026859 | 3763.93 |
| Top-K analysis | 0.015049 | 840.37 |

**Measured speedup: 1.78x**

**Peak traced memory reduction: 77.67%**

Full analysis retains and orders every scored finding. Top-K analysis instead uses a generator and bounded heap-based selection to retrieve only the highest-priority findings.

This approach reduces ranking memory requirements and avoids fully ordering findings that will not be returned to the caller.

Both implementations evaluate all current observations. The optimization applies to priority retrieval rather than network scanning or observation scoring.

## Computational Complexity

The following variables describe the workload:

- N: Number of historical observations.
- M: Number of current observations.
- Q: Number of historical lookups.
- E: Number of expected ports.
- F: Number of scored findings.
- K: Number of requested priority findings.

| Operation | Time Complexity | Auxiliary Space Complexity |
|---|---|---|
| Repeated linear lookups | O(NQ) worst case | O(1), excluding results |
| Dictionary construction | O(N) average | O(N) |
| Indexed historical lookups | O(Q) average | O(1), excluding index and results |
| Expected port set construction | O(E) average | O(E) |
| Expected port membership | O(1) average per check | O(1) |
| Full priority ranking | O(F log F) | O(F) |
| Top-K priority ranking | O(F log K), for K >= 2 | O(K) |

Including historical indexing, expected port set construction, observation evaluation, and ranking, full analysis has an average-case time complexity of O(N + E + M + F log F).

For K >= 2, Top-K analysis has an average-case time complexity of O(N + E + M + F log K). When K equals one, priority selection requires linear time in the number of findings.

## Correctness Verification

Before collecting performance measurements, the benchmark verifies that:

- Linear and dictionary-based lookups produce identical historical statuses.
- Top-K analysis returns the same findings as the corresponding prefix of full analysis.

Both correctness checks passed.

The application also passed all 73 automated tests at this development checkpoint.

## Limitations

The benchmark represents a controlled synthetic workload executed on a single development environment. Performance may vary depending on hardware, Python version, dataset characteristics, and the number of requested findings.

Peak traced memory represents Python allocations during the measured operation rather than total system memory consumption.

The synthetic dataset exceeds the application's maximum live scan size to evaluate algorithmic scalability independently of network operations.

## Conclusion

Dictionary indexing significantly improves historical lookup performance at the cost of additional memory consumption. Generator-based Top-K retrieval improves both execution time and peak traced memory usage when only a limited number of prioritized findings are required.

These results demonstrate how appropriate data structure selection and algorithm design can improve application efficiency while preserving correctness.

## Reproducing the Benchmark

From the project root directory, execute:

```bash
python -m benchmarks.benchmark_analysis
```

The recorded benchmark output is available in `benchmark_results.txt`.