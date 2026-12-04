import math
import struct
import wave

import pytest

from dubforge.cli import main
from dubforge.media.probe import probe
from dubforge.media.runner import CommandRunner
from dubforge.media.video import mux_video


pytestmark = pytest.mark.media


def decode_audio(path, output):
    CommandRunner().run(
        "ffmpeg", "-v", "error", "-y",
        "-i", str(path),
        "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le",
        str(output),
    )

    with wave.open(str(output), "rb") as audio:
        rate = audio.getframerate()
        frames = audio.getnframes()
        data = audio.readframes(frames)

    samples = struct.unpack(
        f"<{frames}h", data
    )

    return rate, samples


def amplitude(samples, rate, frequency, start, end):
    window = samples[
        int(start * rate):int(end * rate)
    ]

    assert window

    real = sum(
        value * math.cos(
            2 * math.pi * frequency * i / rate
        )
        for i, value in enumerate(window)
    )

    imag = sum(
        value * math.sin(
            2 * math.pi * frequency * i / rate
        )
        for i, value in enumerate(window)
    )

    return 2 * math.hypot(real, imag) / len(window)


@pytest.mark.parametrize(
    "volume", [0.0, 0.25, 1.0]
)
def test_real_audio_mixing(
    sample_video, tmp_path, volume
):
    runner = CommandRunner()

    dubbed = tmp_path / "dub.wav"
    output = tmp_path / "mixed.mp4"

    runner.run(
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi",
        "-i", "sine=frequency=440:duration=0.8",
        str(dubbed),
    )

    original = probe(sample_video, runner)

    mux_video(
        sample_video, dubbed, output,
        original.duration, runner,
        background_volume=volume,
    )

    result = probe(output, runner)

    assert result.has_video
    assert result.has_audio

    assert result.duration == pytest.approx(
        original.duration, abs=0.08
    )

    rate, samples = decode_audio(
        output, tmp_path / "decoded.wav"
    )

    assert len(samples) / rate == pytest.approx(
        original.duration, abs=0.1
    )

    dubbed_level = amplitude(
        samples, rate, 440, 0.2, 0.6
    )

    original_level = amplitude(
        samples, rate, 220, 0.2, 0.6
    )

    late_original = amplitude(
        samples, rate, 220, 1.2, 1.6
    )

    assert dubbed_level > 500

    if volume == 0:
        assert original_level < 100
        assert late_original < 100
    else:
        assert original_level > 200
        assert late_original > 200


def test_background_mixing_cli(
    sample_video, tmp_path
):
    output = tmp_path / "dubbed.mp4"

    result = main([
        "dub", str(sample_video), "hi",
        "--provider", "demo",
        "--output", str(output),
        "--background-volume", "0.25",
    ])

    assert result == 0
    assert output.is_file()

    rate, samples = decode_audio(
        output, tmp_path / "cli.wav"
    )

    assert amplitude(
        samples, rate, 220, 0.1, 0.4
    ) > 200
