import json
import wave

from pathlib import Path

import pytest

from dubforge.cli import main
from dubforge.harness.audio_evaluation import evaluate_audio
from dubforge.media.runner import CommandRunner


pytestmark = pytest.mark.media


@pytest.mark.parametrize(
    "hypothesis,expected_code",
    [
        ("hello world", 0),
        ("incorrect transcript", 1),
    ],
)
def test_audio_evaluation_cli(
    sample_video,
    tmp_path,
    capsys,
    hypothesis,
    expected_code,
):
    reference_file = tmp_path / "reference.txt"
    hypothesis_file = tmp_path / "hypothesis.txt"

    reference_file.write_text(
        "hello world", encoding="utf-8"
    )

    hypothesis_file.write_text(
        hypothesis, encoding="utf-8"
    )

    assert main([
        "eval-audio", str(sample_video),
        "--reference", str(reference_file),
        "--hypothesis", str(hypothesis_file),
    ]) == expected_code

    report = json.loads(
        capsys.readouterr().out
    )

    assert report["passed"] is (expected_code == 0)

    assert report["duration_drift_ms"] <= 80


def test_real_duration_drift(
    sample_video, tmp_path
):
    video = tmp_path / "drift.mp4"

    CommandRunner().run(
        "ffmpeg",
        "-v", "error", "-y",
        "-f", "lavfi",
        "-i", "color=c=blue:s=160x120:r=25:d=2",
        "-f", "lavfi",
        "-i", "sine=frequency=440:duration=1",
        "-c:v", "libx264",
        "-c:a", "aac",
        str(video),
    )

    report = evaluate_audio(
        video,
        "hello world",
        hypothesis="hello world",
    )

    assert report["wer"] == 0
    assert report["cer"] == 0

    assert report["duration_drift_ms"] == pytest.approx(
        1000, abs=50
    )

    assert report["checks"]["duration_drift"] is False
    assert report["passed"] is False


def test_asr_audio_extraction(sample_video):
    class TestTranscriber:
        def __init__(self):
            self.path = None

        def transcribe(self, audio, language):
            self.path = Path(audio)

            assert language == "en-US"

            with wave.open(str(audio), "rb") as handle:
                assert handle.getnchannels() == 1
                assert handle.getframerate() == 16000
                assert handle.getsampwidth() == 2
                assert handle.getnframes() > 0

            return "hello world"

    transcriber = TestTranscriber()

    report = evaluate_audio(
        sample_video,
        "hello world",
        transcriber=transcriber,
    )

    assert report["passed"] is True
    assert report["transcript_source"] == "asr"
    assert transcriber.path is not None
    assert not transcriber.path.exists()
