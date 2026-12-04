from threading import Barrier, Event, Lock

import pytest

from dubforge.cli import parser
from dubforge.config import DubConfig
from dubforge.errors import ValidationError, ProviderError
from dubforge.providers.demo import demo_providers
from dubforge.services.parallel import ordered_map
from dubforge.services.pipeline import DubbingPipeline


@pytest.mark.parametrize(
    "workers", [0, -1, 9, 1.5, True, "2"]
)
def test_invalid_workers(workers):
    with pytest.raises(ValidationError):
        DubConfig(workers=workers).validate()

    with pytest.raises(ValidationError):
        ordered_map(str, [1], workers)


@pytest.mark.parametrize(
    "workers", [1, 2, 8]
)
def test_valid_workers(workers):
    DubConfig(workers=workers).validate()


def test_cli_worker_option():
    args = parser().parse_args([
        "dub", "input.mp4", "hi",
        "--workers", "3",
    ])

    assert args.workers == 3

    defaults = parser().parse_args([
        "dub", "input.mp4", "hi",
    ])

    assert defaults.workers == 1


def test_sequential_execution():
    observed = []

    def task(value):
        observed.append(value)
        return value * 2

    assert ordered_map(
        task, range(5), 1
    ) == [0, 2, 4, 6, 8]

    assert observed == list(range(5))


def test_parallel_execution_preserves_order():
    barrier = Barrier(2)
    second_finished = Event()
    lock = Lock()

    active = 0
    peak = 0
    completed = []

    def task(value):
        nonlocal active, peak

        with lock:
            active += 1
            peak = max(peak, active)

        try:
            if value in (0, 1):
                barrier.wait(timeout=10)

            if value == 0:
                assert second_finished.wait(
                    timeout=10
                )

            with lock:
                completed.append(value)

            if value == 1:
                second_finished.set()

            return value * 10

        finally:
            with lock:
                active -= 1

    result = ordered_map(
        task, range(6), workers=2
    )

    assert result == [0, 10, 20, 30, 40, 50]

    assert completed.index(1) < completed.index(0)

    assert peak == 2
    assert active == 0


def test_failure_stops_new_tasks():
    barrier = Barrier(2)
    lock = Lock()

    started = []
    finished = []

    def task(value):
        with lock:
            started.append(value)

        try:
            barrier.wait(timeout=10)

            raise ProviderError(
                "Simulated worker failure"
            )

        finally:
            with lock:
                finished.append(value)

    with pytest.raises(
        ProviderError,
        match="Simulated worker failure",
    ):
        ordered_map(
            task, range(10), workers=2
        )

    assert sorted(started) == [0, 1]
    assert sorted(finished) == [0, 1]


def test_parallel_requires_provider_factory(
    tmp_path
):
    pipeline = DubbingPipeline(
        demo_providers(),
        DubConfig(workers=2),
    )

    with pytest.raises(
        ValidationError,
        match="provider factory",
    ):
        pipeline.run(
            tmp_path / "input.mp4",
            tmp_path / "output.mp4",
        )


def test_empty_workload():
    assert ordered_map(
        str, [], workers=4
    ) == []
