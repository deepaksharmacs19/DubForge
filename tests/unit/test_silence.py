import pytest

from dubforge.media.silence import parse_silences
from dubforge.services.segments import (
    plan_segments,
    plan_silence_aware,
)


def test_parse_silence_intervals():
    logs = """
    silence_start: 2.0
    silence_end: 2.8 | silence_duration: 0.8
    silence_start: 6.5
    silence_end: 7.1 | silence_duration: 0.6
    """

    assert parse_silences(logs, 10) == [
        (2.0, 2.8),
        (6.5, 7.1),
    ]


def test_empty_silence_logs():
    assert parse_silences("", 10) == []


def test_unmatched_silence_event():
    assert parse_silences(
        "silence_end: 2\nsilence_start: 8",
        10,
    ) == []


def test_silence_interval_clamping():
    logs = "silence_start: -1\nsilence_end: 12"

    assert parse_silences(logs, 10) == [(0, 10)]


def test_prefer_natural_pause():
    segments = plan_silence_aware(
        10, 5, [(4.0, 4.8)]
    )

    assert segments[0].end == pytest.approx(4.4)


def test_no_silence_fallback():
    assert plan_silence_aware(
        10, 3, []
    ) == plan_segments(10, 3)


def test_ignore_distant_pause():
    segments = plan_silence_aware(
        10, 5, [(0.5, 1.0)]
    )

    assert segments[0].end == 5


def test_total_duration_preserved():
    segments = plan_silence_aware(
        20, 5, [
            (4.0, 4.8),
            (8.0, 9.0),
            (12.0, 13.0),
        ]
    )

    assert sum(
        segment.duration for segment in segments
    ) == pytest.approx(20)

    assert segments[0].start == 0
    assert segments[-1].end == 20


def test_segments_contiguous():
    segments = plan_silence_aware(
        12, 4, [(3.0, 3.8)]
    )

    for first, second in zip(
        segments, segments[1:]
    ):
        assert first.end == second.start


def test_maximum_segment_duration():
    segments = plan_silence_aware(
        20, 5, [(4.0, 4.8)]
    )

    assert all(
        0 < segment.duration <= 5.000001
        for segment in segments
    )


def test_invalid_duration():
    with pytest.raises(ValueError):
        parse_silences("", -1)
