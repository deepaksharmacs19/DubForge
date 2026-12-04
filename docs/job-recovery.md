# Interrupted-job recovery

Interrupted dubbing processes may leave running jobs
in the SQLite database.

## Preview stale jobs

    dubforge recover-jobs --db jobs.db

The default inactivity threshold is 3600 seconds.

    dubforge recover-jobs --db jobs.db --older-than-seconds 7200

Previewing candidates does not change job statuses.

## Recover a confirmed stopped job

Copy the id and updated_at values from the preview.

    dubforge recover-jobs --db jobs.db --job-id JOB_ID --expected-updated-at TIMESTAMP --confirm-stopped

Only use confirmation after verifying that the
original process is no longer running.

## Safety

- Recovery requires explicit operator confirmation.
- Completed and failed jobs are excluded.
- Recently updated jobs are excluded.
- Changed timestamps prevent stale snapshot updates.
- Concurrent recovery uses conditional SQLite updates.
- Recovered jobs cannot return to running status.
- Existing database schema is preserved.

## Limitations

Timestamp inactivity alone does not prove process death.
There is no automatic process-liveness detection.
Recovery reconciles metadata only. It does not resume
dubbing or recover partially generated media.
