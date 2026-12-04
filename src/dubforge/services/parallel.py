from concurrent.futures import (
    ThreadPoolExecutor,
    FIRST_COMPLETED,
    wait,
)
from typing import Callable, Iterable, TypeVar

from ..config import validate_workers


T = TypeVar("T")
R = TypeVar("R")


def ordered_map(
    function: Callable[[T], R],
    items: Iterable[T],
    workers: int = 1,
) -> list[R]:
    """Execute bounded tasks and preserve input order."""

    validate_workers(workers)

    if workers == 1:
        return [function(item) for item in items]

    iterator = iter(enumerate(items))
    pending = {}
    results = {}

    executor = ThreadPoolExecutor(
        max_workers=workers,
        thread_name_prefix="dubforge",
    )

    def submit_next():
        try:
            index, item = next(iterator)
        except StopIteration:
            return False

        future = executor.submit(function, item)
        pending[future] = index

        return True

    try:
        for _ in range(workers):
            if not submit_next():
                break

        while pending:
            completed, _ = wait(
                pending,
                return_when=FIRST_COMPLETED,
            )

            for future in sorted(
                completed,
                key=pending.__getitem__,
            ):
                index = pending.pop(future)
                results[index] = future.result()

            while len(pending) < workers:
                if not submit_next():
                    break

        return [
            results[index]
            for index in range(len(results))
        ]

    finally:
        for future in pending:
            future.cancel()

        executor.shutdown(
            wait=True,
            cancel_futures=True,
        )
