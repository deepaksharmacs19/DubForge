import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..errors import MediaError
from .runner import CommandRunner


def stream_durations(
    path: Path,
    runner: CommandRunner,
) -> tuple[Decimal, Decimal]:
    """Return first audio and video stream durations."""

    raw = runner.run(
        "ffprobe",
        "-v", "error",
        "-show_entries",
        "stream=codec_type,duration",
        "-of", "json",
        str(path.resolve()),
    )

    try:
        streams = json.loads(raw)["streams"]

        def duration(kind):
            stream = next(
                item for item in streams
                if item["codec_type"] == kind
            )

            value = Decimal(
                str(stream["duration"])
            )

            if (
                not value.is_finite()
                or value <= 0
                or not math.isfinite(float(value))
            ):
                raise ValueError(
                    "Invalid stream duration"
                )

            return value

        return duration("audio"), duration("video")

    except (
        KeyError,
        TypeError,
        ValueError,
        StopIteration,
        InvalidOperation,
        OverflowError,
    ) as exc:
        raise MediaError(
            "Missing or invalid audio/video stream duration"
        ) from exc
