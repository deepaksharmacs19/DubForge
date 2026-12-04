import json

from decimal import Decimal
from unittest.mock import Mock

import pytest

from dubforge.cli import main
from dubforge.errors import MediaError, ValidationError
from dubforge.evals.metrics import character_error_rate
from dubforge.harness.audio_evaluation import evaluate_audio
from dubforge.media.timing import stream_durations


@pytest.mark.parametrize(
    "reference,hypothesis,expected",
    [
        ("Hello, WORLD!", "hello world", 0),
        ("cat dog", "cat fog", 1 / 6),
        ("a", "abc", 2),
        ("a", "", 1),
    ],
)
def test_character_error_rate(
    reference, hypothesis, expected
):
    assert character_error_rate(
        reference, hypothesis
    ) == pytest.approx(expected)


def make_runner(audio="2.4", video="2.5"):
    return Mock(
        **{
            "run.return_value": json.dumps({
                "streams": [
                    {
                        "codec_type": "audio",
                        "duration": audio,
                    },
                    {
                        "codec_type": "video",
                        "duration": video,
                    },
                ]
            })
        }
    )


def test_stream_durations(tmp_path):
    audio, video = stream_durations(
        tmp_path / "video.mp4",
        make_runner(),
    )

    assert audio == Decimal("2.4")
    assert video == Decimal("2.5")


@pytest.mark.parametrize(
    "streams",
    [
        [],
        [{"codec_type": "audio"}],
        [
            {"codec_type": "audio", "duration": "0"},
            {"codec_type": "video", "duration": "2"},
        ],
        [
            {"codec_type": "audio", "duration": "NaN"},
            {"codec_type": "video", "duration": "2"},
        ],
        [
            {"codec_type": "audio", "duration": "-1"},
            {"codec_type": "video", "duration": "2"},
        ],
    ],
)
def test_invalid_stream_metadata(
    tmp_path, streams
):
    runner = Mock(
        **{
            "run.return_value": json.dumps({
                "streams": streams
            })
        }
    )

    with pytest.raises(MediaError):
        stream_durations(
            tmp_path / "video.mp4",
            runner,
        )


def test_evaluation_boundary(tmp_path):
    video = tmp_path / "video.mp4"
    video.touch()

    report = evaluate_audio(
        video,
        "cat dog",
        hypothesis="cat fog",
        max_wer=0.5,
        max_cer=1 / 6,
        max_drift_ms=100,
        runner=make_runner(),
    )

    assert report["wer"] == 0.5
    assert report["cer"] == pytest.approx(1 / 6)
    assert report["duration_drift_ms"] == 100
    assert report["passed"] is True
    assert all(report["checks"].values())


def test_evaluation_failure(tmp_path):
    video = tmp_path / "video.mp4"
    video.touch()

    report = evaluate_audio(
        video,
        "cat dog",
        hypothesis="",
        runner=make_runner(),
    )

    assert report["passed"] is False
    assert report["wer"] == 1
    assert report["cer"] == 1
    assert not any(report["checks"].values())


def test_empty_reference_rejected(tmp_path):
    with pytest.raises(ValidationError):
        evaluate_audio(
            tmp_path / "video.mp4",
            "!!!",
            hypothesis="hello",
        )


@pytest.mark.parametrize(
    "threshold",
    [
        {"max_wer": -1},
        {"max_cer": float("nan")},
        {"max_drift_ms": float("inf")},
    ],
)
def test_invalid_threshold(tmp_path, threshold):
    with pytest.raises(ValidationError):
        evaluate_audio(
            tmp_path / "video.mp4",
            "hello",
            hypothesis="hello",
            **threshold,
        )


def test_ambiguous_transcript_source(tmp_path):
    with pytest.raises(
        ValidationError, match="exactly one"
    ):
        evaluate_audio(
            tmp_path / "video.mp4",
            "hello",
            hypothesis="hello",
            transcriber=Mock(),
        )


def test_online_asr_requires_consent(capsys):
    assert main([
        "eval-audio", "video.mp4",
        "--reference", "reference.txt",
        "--asr", "google",
    ]) == 1

    captured = capsys.readouterr()

    assert "--allow-network" in captured.err

    report = json.loads(captured.out)
    assert report["passed"] is False
