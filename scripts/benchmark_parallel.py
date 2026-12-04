import json
from statistics import median
from time import perf_counter, sleep

from dubforge.services.parallel import ordered_map


def simulated_task(index):
    sleep(0.1)
    return index


def benchmark(workers, repetitions=3):
    durations = []

    for _ in range(repetitions):
        start = perf_counter()

        result = ordered_map(
            simulated_task,
            range(12),
            workers=workers,
        )

        assert result == list(range(12))

        durations.append(
            perf_counter() - start
        )

    return median(durations)


def main():
    baseline = benchmark(1)
    results = []

    for workers in (1, 2, 4, 8):
        elapsed = (
            baseline if workers == 1
            else benchmark(workers)
        )

        results.append({
            "workers": workers,
            "median_seconds": round(elapsed, 3),
            "speedup": round(
                baseline / elapsed, 2
            ),
        })

    print(json.dumps({
        "workload": "synthetic blocking tasks",
        "tasks": 12,
        "repetitions": 3,
        "results": results,
    }, indent=2))


if __name__ == "__main__":
    main()
