from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dubforge.cli import parser
from dubforge.config import DubConfig
from dubforge.errors import MediaError, ValidationError
from dubforge.media.audio import fit_audio


@pytest.mark.parametrize(
    "limit",
    [0, -1, 0.99, float("nan"),
     float("inf"), float("-inf")],
)
def test_invalid_speech_rate_limit(limit):
    with pytest.raises(
        ValidationError, match="max_speech_rate"
    ):
        DubConfig(max_speech_rate=limit).validate()


@pytest.mark.parametrize(
    "limit", [None, 1.0, 1.5]
)
def test_valid_speech_rate_limit(limit):
    DubConfig(max_speech_rate=limit).validate()


def test_cli_speech_rate_option():
    args = parser().parse_args([
        "dub", "input.mp4", "hi",
        "--max-speech-rate", "1.5",
    ])

    assert args.max_speech_rate == 1.5

    defaults = parser().parse_args([
        "dub", "input.mp4", "hi",
    ])

    assert defaults.max_speech_rate is None


@pytest.mark.parametrize(
    "actual,expected_filter",
    [
        (0.5, None),
        (1.0, None),
        (1.5, "atempo=1.500000000"),
    ],
)
def test_allowed_speech_rate(
    tmp_path, monkeypatch, actual, expected_filter
):
    monkeypatch.setattr(
        "dubforge.media.audio.probe",
        Mock(return_value=SimpleNamespace(
            duration=actual
        )),
    )

    runner = Mock()

    fit_audio(
        tmp_path / "input.wav",
        tmp_path / "output.wav",
        1.0,
        runner,
        max_speech_rate=1.5,
    )

    runner.run.assert_called_once()

    command = runner.run.call_args.args
    filters = command[command.index("-af") + 1]

    if expected_filter is None:
        assert "atempo=" not in filters
    else:
        assert expected_filter in filters

    assert "atrim=end_sample=24000" in filters


def test_excessive_rate_rejected(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "dubforge.media.audio.probe",
        Mock(return_value=SimpleNamespace(
            duration=2.0
        )),
    )

    runner = Mock()
    output = tmp_path / "output.wav"

    with pytest.raises(
        MediaError, match="exceeding configured limit"
    ):
        fit_audio(
            tmp_path / "input.wav",
            output,
            1.0,
            runner,
            max_speech_rate=1.5,
        )

    runner.run.assert_not_called()
    assert not output.exists()


@pytest.mark.parametrize(
    "duration",
    [0, -1, float("nan"), float("inf")],
)
def test_invalid_target_duration(tmp_path, duration):
    runner = Mock()

    with pytest.raises(
        MediaError, match="target duration"
    ):
        fit_audio(
            tmp_path / "input.wav",
            tmp_path / "output.wav",
            duration,
            runner,
        )

    runner.run.assert_not_called()


def test_default_behavior_preserved(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "dubforge.media.audio.probe",
        Mock(return_value=SimpleNamespace(
            duration=4.0
        )),
    )

    runner = Mock()

    fit_audio(
        tmp_path / "input.wav",
        tmp_path / "output.wav",
        1.0,
        runner,
    )

    command = runner.run.call_args.args
    filters = command[command.index("-af") + 1]

    assert filters.count("atempo=2") == 2


def test_direct_invalid_limit(tmp_path):
    runner = Mock()

    with pytest.raises(ValidationError):
        fit_audio(
            tmp_path / "input.wav",
            tmp_path / "output.wav",
            1.0,
            runner,
            max_speech_rate=0.5,
        )

    runner.run.assert_not_called()
