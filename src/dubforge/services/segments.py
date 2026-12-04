import math
from ..models import Segment
from ..errors import ValidationError

def plan_segments(duration: float, size: float) -> list[Segment]:
    if not all(math.isfinite(x) and x > 0 for x in (duration, size)):
        raise ValidationError("Invalid segment dimensions")
    return [Segment(i, i * size, min((i + 1) * size, duration))
            for i in range(math.ceil(duration / size)) if i * size < duration]

def plan_silence_aware(
    duration: float,
    size: float,
    silences: list[tuple[float, float]],
) -> list[Segment]:
    """Prefer nearby pauses without exceeding segment size."""

    from bisect import bisect_right

    fallback = plan_segments(duration, size)

    pauses = sorted({
        (max(0.0, start) + min(duration, end)) / 2
        for start, end in silences
        if math.isfinite(start)
        and math.isfinite(end)
        and max(0.0, start) < min(duration, end)
    })

    if not pauses:
        return fallback

    segments = []
    start = 0.0

    while start < duration:
        target = min(start + size, duration)
        end = target

        if target < duration:
            minimum = start + size * 0.75
            index = bisect_right(pauses, target) - 1

            if index >= 0:
                candidate = pauses[index]

                if minimum <= candidate <= target:
                    end = candidate

        segments.append(
            Segment(len(segments), start, end)
        )

        start = end

    return segments
