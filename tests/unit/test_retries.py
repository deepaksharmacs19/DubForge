from types import SimpleNamespace
from unittest.mock import Mock
from urllib.error import HTTPError
import sys
import ssl

import pytest

from dubforge.errors import ProviderError
from dubforge.providers.retries import (
    is_transient,
    retry_call,
)
from dubforge.providers.google_tts import GoogleTTS


@pytest.fixture
def delays(monkeypatch):
    sleeper = Mock()

    monkeypatch.setattr(
        "dubforge.providers.retries.sleep",
        sleeper,
    )

    return sleeper


@pytest.mark.parametrize(
    "code", [408, 429, 500, 502, 503, 504]
)
def test_retryable_status(code):
    error = HTTPError(
        "https://example.invalid",
        code, "Failure", None, None
    )

    assert is_transient(error)


@pytest.mark.parametrize(
    "code", [400, 401, 403, 404]
)
def test_permanent_status(code):
    error = HTTPError(
        "https://example.invalid",
        code, "Failure", None, None
    )

    assert not is_transient(error)


def test_success_without_retry(delays):
    operation = Mock(return_value="success")

    assert retry_call(operation) == "success"

    operation.assert_called_once()
    delays.assert_not_called()


def test_recovery_after_timeout(delays):
    operation = Mock(
        side_effect=[TimeoutError(), "success"]
    )

    assert retry_call(operation) == "success"
    assert operation.call_count == 2

    delays.assert_called_once_with(1)


def test_retry_limit(delays):
    error = TimeoutError("Network timeout")

    operation = Mock(side_effect=error)

    with pytest.raises(TimeoutError) as caught:
        retry_call(operation)

    assert caught.value is error
    assert operation.call_count == 3

    assert [
        call.args[0] for call in delays.call_args_list
    ] == [1, 2]


def test_permanent_failure_not_retried(delays):
    operation = Mock(
        side_effect=ValueError("Invalid language")
    )

    with pytest.raises(ValueError):
        retry_call(operation)

    operation.assert_called_once()
    delays.assert_not_called()


def test_wrapped_network_error():
    error = RuntimeError("Provider failed")
    error.__cause__ = ConnectionResetError()

    assert is_transient(error)


def test_googletrans_status_message():
    error = Exception(
        'Unexpected status code "429" from google'
    )

    assert is_transient(error, googletrans=True)
    assert not is_transient(error)


def test_gtts_response_status():
    error = RuntimeError("Rate limited")
    error.rsp = SimpleNamespace(status_code=429)

    assert is_transient(error)


def test_ssl_error_not_retried():
    assert not is_transient(
        ssl.SSLError("Certificate verification failed")
    )


def test_missing_dependency_not_retried():
    assert not is_transient(
        ImportError("Missing provider")
    )


def test_tts_recovers_without_partial_output(
    monkeypatch, tmp_path, delays
):
    output = tmp_path / "speech.mp3"
    attempts = []

    class TTS:
        def __init__(self, **kwargs):
            pass

        def save(self, path):
            from pathlib import Path

            attempts.append(path)
            file = Path(path)

            if len(attempts) == 1:
                file.write_bytes(b"partial")
                raise TimeoutError()

            file.write_bytes(b"complete audio")

    monkeypatch.setitem(
        sys.modules,
        "gtts",
        SimpleNamespace(gTTS=TTS),
    )

    GoogleTTS().synthesize("Hello", "en", output)

    assert len(attempts) == 2
    assert output.read_bytes() == b"complete audio"
    assert list(tmp_path.iterdir()) == [output]


def test_failed_tts_preserves_existing_output(
    monkeypatch, tmp_path, delays
):
    output = tmp_path / "speech.mp3"
    output.write_bytes(b"original audio")

    class TTS:
        def __init__(self, **kwargs):
            pass

        def save(self, path):
            from pathlib import Path

            Path(path).write_bytes(b"partial")
            raise TimeoutError()

    monkeypatch.setitem(
        sys.modules,
        "gtts",
        SimpleNamespace(gTTS=TTS),
    )

    with pytest.raises(ProviderError):
        GoogleTTS().synthesize("Hello", "en", output)

    assert output.read_bytes() == b"original audio"
    assert list(tmp_path.iterdir()) == [output]
