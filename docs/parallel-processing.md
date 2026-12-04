# Parallel segment processing

DubForge supports bounded parallel segment execution.

## Usage

    dubforge dub input.mp4 hi --provider demo --workers 2

Online providers require network consent:

    dubforge dub input.mp4 hi --allow-network --workers 2

## Configuration

- Default worker count: 1.
- Supported worker counts: 1 through 8.
- Existing sequential behavior is preserved by default.

## Architecture

The scheduler keeps at most the configured number
of submitted tasks in flight.

Each worker receives its own provider bundle.
Custom parallel pipelines require a provider factory
that creates independent provider instances.

Segment media files are isolated by segment index.
Results are collected in original input order.

SQLite updates and final media publication remain
on the main thread.

## Failure handling

Once a worker failure is observed, the scheduler
stops submitting new tasks and cancels pending work.

Already-running tasks are allowed to finish before
temporary files are removed.

The final video is not published on segment failure.

## Benchmark

    python scripts/benchmark_parallel.py

The benchmark measures synthetic blocking-task
performance using median elapsed time.

## Limitations

Synthetic benchmark results do not establish actual
video dubbing speedup.

Online providers may impose rate limits.

Multiple FFmpeg processes increase resource usage.
Local models may consume additional memory.

Running threads cannot be forcibly cancelled.
Parallel database status records an aggregate stage.

Custom provider factories must be thread-safe and
must not return shared mutable provider instances.
