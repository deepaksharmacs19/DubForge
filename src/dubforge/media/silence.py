import math
import re
from pathlib import Path

from .runner import CommandRunner


EVENT_PATTERN = re.compile(
    r"silence_(start|end):\s*"
    r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)"
    r"(?:[eE][-+]?\d+)?)"
)


def parse_silences(
    output: str,
    duration: float,
) -> list[tuple[float, float]]:
    """Parse complete silence intervals from FFmpeg logs."""

    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid audio duration")

    intervals = []
    start = None

    for match in EVENT_PATTERN.finditer(output):
        event, value = match.groups()
        timestamp = float(value)

        if not math.isfinite(timestamp):
            continue

        timestamp = max(0.0, min(duration, timestamp))

        if event == "start":
            start = timestamp

        elif start is not None:
            if timestamp > start:
                intervals.append((start, timestamp))
            start = None

    return sorted(intervals)


def detect_silences(
    source: Path,
    duration: float,
    runner: CommandRunner,
) -> list[tuple[float, float]]:
    """Detect quiet intervals in the first audio stream."""

    output = runner.run(
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-nostats",
        "-v", "info",
        "-i", str(source.resolve()),
        "-map", "0:a:0",
        "-vn",
        "-af", "silencedetect=noise=-35dB:d=0.25",
        "-f", "null",
        "-",
        capture_stderr=True,
    )

    return parse_silences(output, duration)
