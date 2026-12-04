import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dubforge.cli import main
from dubforge.errors import ProviderError
from dubforge.providers.whisper_asr import WhisperSpeech


@pytest.fixture
def model_path(tmp_path):
    folder = tmp_path / "model"
    folder.mkdir()

    for filename in (
        "model.bin",
        "config.json",
        "tokenizer.json",
    ):
        (folder / filename).touch()

    return folder


@pytest.fixture
def fake_model(monkeypatch):
    model = Mock()

    model.transcribe.return_value = (
        [
            SimpleNamespace(text=" Hello "),
            SimpleNamespace(text=" world "),
        ],
        None,
    )

    loader = Mock(return_value=model)

    monkeypatch.setitem(
        sys.modules,
        "faster_whisper",
        SimpleNamespace(WhisperModel=loader),
    )

    return loader, model


def test_lazy_loading(
    model_path, fake_model
):
    loader, _ = fake_model

    WhisperSpeech(model_path)

    loader.assert_not_called()


def test_cpu_transcription(
    model_path, fake_model, tmp_path
):
    loader, model = fake_model
    provider = WhisperSpeech(model_path)
    audio = tmp_path / "audio.wav"

    assert provider.transcribe(
        audio, "en-US"
    ) == "Hello world"

    loader.assert_called_once_with(
        str(model_path.resolve()),
        device="cpu",
        compute_type="int8",
        local_files_only=True,
    )

    model.transcribe.assert_called_once_with(
        str(audio),
        language="en",
        task="transcribe",
        beam_size=5,
        condition_on_previous_text=False,
    )


def test_model_reused(
    model_path, fake_model, tmp_path
):
    loader, _ = fake_model

    provider = WhisperSpeech(model_path)

    provider.transcribe(tmp_path / "a.wav", "hi-IN")
    provider.transcribe(tmp_path / "b.wav", "hi-IN")

    loader.assert_called_once()


def test_empty_transcription(
    model_path, fake_model, tmp_path
):
    _, model = fake_model
    model.transcribe.return_value = ([], None)

    provider = WhisperSpeech(model_path)

    assert provider.transcribe(
        tmp_path / "audio.wav", "en"
    ) == ""


def test_missing_model_directory(tmp_path):
    with pytest.raises(
        ProviderError, match="directory"
    ):
        WhisperSpeech(tmp_path / "missing")


@pytest.mark.parametrize(
    "filename",
    ["model.bin", "config.json", "tokenizer.json"],
)
def test_missing_model_files(model_path, filename):
    (model_path / filename).unlink()

    with pytest.raises(
        ProviderError, match="model file missing"
    ):
        WhisperSpeech(model_path)


def test_missing_dependency(
    model_path, monkeypatch, tmp_path
):
    monkeypatch.setitem(
        sys.modules, "faster_whisper", None
    )

    provider = WhisperSpeech(model_path)

    with pytest.raises(
        ProviderError, match="whisper"
    ):
        provider.transcribe(
            tmp_path / "audio.wav", "en"
        )


def test_model_load_failure(
    model_path, fake_model, tmp_path
):
    loader, _ = fake_model

    error = RuntimeError("Invalid model")
    loader.side_effect = error

    provider = WhisperSpeech(model_path)

    with pytest.raises(ProviderError) as caught:
        provider.transcribe(
            tmp_path / "audio.wav", "en"
        )

    assert caught.value.__cause__ is error


def test_lazy_generator_failure(
    model_path, fake_model, tmp_path
):
    _, model = fake_model
    error = RuntimeError("Decoding failed")

    def broken_segments():
        yield SimpleNamespace(text="Hello")
        raise error

    model.transcribe.return_value = (
        broken_segments(), None
    )

    provider = WhisperSpeech(model_path)

    with pytest.raises(ProviderError) as caught:
        provider.transcribe(
            tmp_path / "audio.wav", "en"
        )

    assert caught.value.__cause__ is error


def test_network_consent_preserved(model_path):
    result = main([
        "dub", "input.mp4", "hi",
        "--whisper-model", str(model_path),
    ])

    assert result == 1


def test_demo_rejects_whisper(model_path):
    result = main([
        "dub", "input.mp4", "hi",
        "--provider", "demo",
        "--whisper-model", str(model_path),
    ])

    assert result == 1


def test_cli_selects_whisper(
    model_path, monkeypatch, tmp_path
):
    output = tmp_path / "output.mp4"

    result = SimpleNamespace(
        output=output,
        duration=2.5,
        captions=[],
        job_id=None,
    )

    pipeline = Mock()
    pipeline.return_value.run.return_value = result

    monkeypatch.setattr(
        "dubforge.cli.DubbingPipeline", pipeline
    )

    assert main([
        "dub", str(tmp_path / "input.mp4"), "hi",
        "--output", str(output),
        "--allow-network",
        "--whisper-model", str(model_path),
    ]) == 0

    providers = pipeline.call_args.args[0]

    assert isinstance(
        providers.transcriber, WhisperSpeech
    )

    assert providers.transcriber.model_path == model_path.resolve()
