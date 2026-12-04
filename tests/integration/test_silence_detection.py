import math
import shutil
import struct
import wave

import pytest

from dubforge.config import DubConfig
from dubforge.media.runner import CommandRunner
from dubforge.media.silence import detect_silences
from dubforge.providers.registry import get_providers
from dubforge.services.pipeline import DubbingPipeline
from dubforge.services.segments import plan_silence_aware


pytestmark = pytest.mark.media


@pytest.fixture
def synthetic_audio(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg unavailable")

    path = tmp_path / "sample.wav"
    rate = 16000

    tone = b"".join(
        struct.pack(
            "<h",
            int(8000 * math.sin(
                2 * math.pi * 440 * n / rate
            )),
        )
        for n in range(rate)
    )

    silence = b"\x00\x00" * (rate // 2)

    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(tone + silence + tone)

    return path


def test_real_silence_detection(synthetic_audio):
    intervals = detect_silences(
        synthetic_audio,
        2.5,
        CommandRunner(),
    )

    assert len(intervals) == 1
    start, end = intervals[0]

    assert start == pytest.approx(1.0, abs=0.03)
    assert end == pytest.approx(1.5, abs=0.03)


def test_real_silence_segmentation(synthetic_audio):
    intervals = detect_silences(
        synthetic_audio,
        2.5,
        CommandRunner(),
    )

    segments = plan_silence_aware(
        2.5, 1.5, intervals
    )

    assert segments[0].end == pytest.approx(
        1.25, abs=0.03
    )

    assert segments[-1].end == 2.5


def test_pipeline_silence_aware(
    sample_video, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "dubforge.services.pipeline.detect_silences",
        lambda *args: [(1.0, 1.5)],
    )

    config = DubConfig(
        segment_seconds=1.5,
        silence_aware=True,
    )

    pipeline = DubbingPipeline(
        get_providers("demo"),
        config,
    )

    output = tmp_path / "dubbed.mp4"
    result = pipeline.run(sample_video, output)

    assert output.is_file()
    assert result.captions[0].segment.end == pytest.approx(1.25)
    assert result.captions[-1].segment.end == pytest.approx(
        result.duration
    )
