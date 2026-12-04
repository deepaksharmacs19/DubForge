from contextlib import contextmanager
from pathlib import Path
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta

class JobStore:
    """Optional local job metadata. Never stores media or transcripts."""
    def __init__(self, path: Path):
        self.path = path
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
              id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
              source_lang TEXT NOT NULL, target_lang TEXT NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('running','succeeded','failed')),
              stage TEXT NOT NULL)""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def start(self, source: str, target: str) -> str:
        job = uuid.uuid4().hex
        now = self.now()
        with self.connect() as db:
            db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?)", (job, now, now, source, target, "running", "validate"))
        return job

    def update(self, job: str, stage: str, status: str = "running"):
        with self.connect() as db:
            cursor = db.execute(
                "UPDATE jobs SET updated_at=?, stage=?, status=? "
                "WHERE id=? AND status='running'",
                (self.now(), stage, status, job),
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "Job does not exist or is no longer running"
                )

    def recent(self, limit: int = 20) -> list[dict]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1..1000")
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,))]


    @staticmethod
    def recovery_cutoff(older_than_seconds: int) -> str:
        if (
            not isinstance(older_than_seconds, int)
            or not 1 <= older_than_seconds <= 31536000
        ):
            raise ValueError(
                "Recovery age must be between 1 and 31536000 seconds"
            )

        return (
            datetime.now(timezone.utc)
            - timedelta(seconds=older_than_seconds)
        ).isoformat()

    def stale_jobs(
        self, older_than_seconds: int = 3600
    ) -> list[dict]:
        cutoff = self.recovery_cutoff(
            older_than_seconds
        )

        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM jobs
                WHERE status = 'running'
                  AND julianday(updated_at) <= julianday(?)
                ORDER BY updated_at, id
                """,
                (cutoff,),
            )

            return [dict(row) for row in rows]

    def recover_job(
        self,
        job: str,
        expected_updated_at: str,
        older_than_seconds: int = 3600,
    ) -> bool:
        """Recover one confirmed stopped job using an atomic update."""

        cutoff = self.recovery_cutoff(
            older_than_seconds
        )

        with self.connect() as db:
            cursor = db.execute(
                """
                UPDATE jobs
                SET status = 'failed',
                    stage = 'interrupted',
                    updated_at = ?
                WHERE id = ?
                  AND status = 'running'
                  AND updated_at = ?
                  AND julianday(updated_at) <= julianday(?)
                """,
                (
                    self.now(),
                    job,
                    expected_updated_at,
                    cutoff,
                ),
            )

            return cursor.rowcount == 1
