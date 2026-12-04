import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dubforge.errors import ProviderError
from dubforge.providers.google_asr import GoogleSpeech
from dubforge.providers.google_translate import GoogleTranslation
from dubforge.providers.google_tts import GoogleTTS


class UnknownValueError(Exception):
    pass


class RateLimitError(Exception):
    status_code = 429


def invoke_provider(provider, tmp_path):
    if provider == "asr":
        return GoogleSpeech().transcribe(
            tmp_path / "input.wav", "en-US"
        )

    if provider == "translation":
        return GoogleTranslation().translate(
            "Hello", "en", "hi"
        )

    if provider == "tts":
        return GoogleTTS().synthesize(
            "Hello", "en", tmp_path / "speech.mp3"
        )

    raise ValueError("Unknown test provider")


def install_mock_provider(
    monkeypatch, provider, error=None, response=None
):
    if provider == "asr":
        recognizer = SimpleNamespace(
            record=Mock(return_value=b"audio"),
            recognize_google=Mock(
                return_value=response,
                side_effect=error,
            ),
        )

        monkeypatch.setitem(
            sys.modules,
            "speech_recognition",
            SimpleNamespace(
                Recognizer=lambda: recognizer,
                AudioFile=lambda path: nullcontext(path),
                UnknownValueError=UnknownValueError,
            ),
        )

    elif provider == "translation":
        class Client:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def translate(self, *args, **kwargs):
                if error is not None:
                    raise error
                return response

        monkeypatch.setitem(
            sys.modules,
            "googletrans",
            SimpleNamespace(
                Translator=Client,
                LANGUAGES={
                    "en": "English",
                    "hi": "Hindi",
                },
            ),
        )

    elif provider == "tts":
        monkeypatch.setitem(
            sys.modules,
            "gtts",
            SimpleNamespace(
                gTTS=lambda **kwargs: SimpleNamespace(
                    save=Mock(side_effect=error)
                )
            ),
        )

        monkeypatch.setitem(
            sys.modules,
            "gtts.lang",
            SimpleNamespace(
                tts_langs=lambda: {"en": "English"}
            ),
        )


@pytest.mark.parametrize(
    "provider,module",
    [
        ("asr", "speech_recognition"),
        ("translation", "googletrans"),
        ("tts", "gtts"),
    ],
)
def test_missing_dependency(
    monkeypatch, tmp_path, provider, module
):
    monkeypatch.setitem(sys.modules, module, None)

    with pytest.raises(ProviderError, match="online"):
        invoke_provider(provider, tmp_path)

    assert not (tmp_path / "speech.mp3").exists()


@pytest.mark.parametrize(
    "provider",
    ["asr", "translation", "tts"],
)
def test_provider_timeout(
    monkeypatch, tmp_path, provider
):
    error = TimeoutError("Request timed out")

    install_mock_provider(
        monkeypatch, provider, error=error
    )

    with pytest.raises(ProviderError) as caught:
        invoke_provider(provider, tmp_path)

    assert caught.value.__cause__ is error
    assert not (tmp_path / "speech.mp3").exists()


@pytest.mark.parametrize(
    "provider",
    ["asr", "translation", "tts"],
)
def test_provider_rate_limit(
    monkeypatch, tmp_path, provider
):
    error = RateLimitError("Too many requests")

    install_mock_provider(
        monkeypatch, provider, error=error
    )

    with pytest.raises(ProviderError) as caught:
        invoke_provider(provider, tmp_path)

    assert caught.value.__cause__ is error
    assert not (tmp_path / "speech.mp3").exists()


@pytest.mark.parametrize(
    "response",
    [None, SimpleNamespace()],
)
def test_malformed_translation_response(
    monkeypatch, tmp_path, response
):
    install_mock_provider(
        monkeypatch,
        "translation",
        response=response,
    )

    with pytest.raises(ProviderError) as caught:
        invoke_provider("translation", tmp_path)

    assert isinstance(
        caught.value.__cause__, AttributeError
    )


def test_asr_invalid_audio(monkeypatch, tmp_path):
    error = ValueError("Invalid WAV format")

    install_mock_provider(
        monkeypatch, "asr"
    )

    monkeypatch.setattr(
        sys.modules["speech_recognition"],
        "AudioFile",
        Mock(side_effect=error),
    )

    with pytest.raises(ProviderError) as caught:
        invoke_provider("asr", tmp_path)

    assert caught.value.__cause__ is error


def test_tts_invalid_response(monkeypatch, tmp_path):
    error = ValueError("Invalid audio payload")

    install_mock_provider(
        monkeypatch, "tts", error=error
    )

    with pytest.raises(ProviderError) as caught:
        invoke_provider("tts", tmp_path)

    assert caught.value.__cause__ is error
    assert not (tmp_path / "speech.mp3").exists()
