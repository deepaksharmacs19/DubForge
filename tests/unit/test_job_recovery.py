import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest

from dubforge.cli import main
from dubforge.storage.jobs import JobStore


@pytest.fixture
def store(tmp_path):
    return JobStore(tmp_path / "jobs.db")


def age_job(store, job, hours=2):
    timestamp = (
        datetime.now(timezone.utc)
        - timedelta(hours=hours)
    ).isoformat()

    with store.connect() as db:
        db.execute(
            "UPDATE jobs SET updated_at=? WHERE id=?",
            (timestamp, job),
        )

    return timestamp


def get_job(store, job):
    with store.connect() as db:
        row = db.execute(
            "SELECT * FROM jobs WHERE id=?",
            (job,),
        ).fetchone()

        return dict(row)


def test_stale_job_preview(store):
    stale = store.start("en", "hi")
    age_job(store, stale)

    fresh = store.start("en", "hi")

    completed = store.start("en", "hi")
    store.update(completed, "complete", "succeeded")
    age_job(store, completed)

    failed = store.start("en", "hi")
    store.update(failed, "mux", "failed")
    age_job(store, failed)

    candidates = store.stale_jobs(3600)

    assert [row["id"] for row in candidates] == [stale]
    assert get_job(store, stale)["status"] == "running"
    assert get_job(store, fresh)["status"] == "running"
    assert get_job(store, completed)["status"] == "succeeded"
    assert get_job(store, failed)["status"] == "failed"


def test_recovery_after_restart(store):
    job = store.start("en", "hi")
    timestamp = age_job(store, job)

    reopened = JobStore(store.path)

    assert reopened.recover_job(job, timestamp)

    row = get_job(reopened, job)

    assert row["status"] == "failed"
    assert row["stage"] == "interrupted"

    assert not reopened.recover_job(job, timestamp)


def test_changed_snapshot_rejected(store):
    job = store.start("en", "hi")
    old_timestamp = age_job(store, job, hours=3)

    age_job(store, job, hours=2)

    assert not store.recover_job(
        job, old_timestamp
    )

    assert get_job(store, job)["status"] == "running"


def test_fresh_job_not_recovered(store):
    job = store.start("en", "hi")

    timestamp = get_job(store, job)["updated_at"]

    assert not store.recover_job(
        job, timestamp, 3600
    )

    assert get_job(store, job)["status"] == "running"


def test_recovered_job_cannot_be_reopened(store):
    job = store.start("en", "hi")
    timestamp = age_job(store, job)

    assert store.recover_job(job, timestamp)

    with pytest.raises(
        ValueError, match="no longer running"
    ):
        store.update(job, "mux")

    assert get_job(store, job)["status"] == "failed"


def test_concurrent_recovery(store):
    job = store.start("en", "hi")
    timestamp = age_job(store, job)

    barrier = Barrier(2)

    def recover():
        worker = JobStore(store.path)
        barrier.wait(timeout=10)

        return worker.recover_job(
            job, timestamp
        )

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:
        first = executor.submit(recover)
        second = executor.submit(recover)

        outcomes = [
            first.result(timeout=20),
            second.result(timeout=20),
        ]

    assert sorted(outcomes) == [False, True]
    assert get_job(store, job)["status"] == "failed"


@pytest.mark.parametrize(
    "age", [0, -1, 31536001]
)
def test_invalid_recovery_age(store, age):
    with pytest.raises(ValueError):
        store.stale_jobs(age)


def test_cli_preview_and_recovery(store, capsys):
    job = store.start("en", "hi")
    timestamp = age_job(store, job)

    command = [
        "recover-jobs",
        "--db", str(store.path),
    ]

    assert main(command) == 0

    preview = json.loads(
        capsys.readouterr().out
    )

    assert preview["mode"] == "preview"
    assert preview["total"] == 1
    assert preview["candidates"][0]["id"] == job

    assert get_job(store, job)["status"] == "running"

    assert main(command + [
        "--job-id", job,
        "--expected-updated-at", timestamp,
        "--confirm-stopped",
    ]) == 0

    result = json.loads(
        capsys.readouterr().out
    )

    assert result["recovered"] is True
    assert get_job(store, job)["status"] == "failed"


def test_cli_requires_confirmation(store):
    job = store.start("en", "hi")
    timestamp = age_job(store, job)

    assert main([
        "recover-jobs",
        "--db", str(store.path),
        "--job-id", job,
        "--expected-updated-at", timestamp,
    ]) == 1

    assert get_job(store, job)["status"] == "running"


def test_cli_missing_database(tmp_path):
    path = tmp_path / "missing.db"

    assert main([
        "recover-jobs",
        "--db", str(path),
    ]) == 1

    assert not path.exists()
